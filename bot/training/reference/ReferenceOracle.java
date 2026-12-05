package com.hackathon.retail.service;

// Runs the ORIGINAL compiled services against in-memory repository doubles.
// This is service-level differential validation, not an HTTP/database test.
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hackathon.retail.config.*;
import com.hackathon.retail.domain.*;
import com.hackathon.retail.repository.*;
import java.io.*;
import java.lang.reflect.*;
import java.time.*;
import java.util.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

public class ReferenceOracle {
    static final ObjectMapper JSON = new ObjectMapper();
    static void id(Object o, long id) throws Exception {
        Field f = o.getClass().getDeclaredField("id"); f.setAccessible(true); f.set(o, id);
    }
    static Object call(Object o, String name, Class<?>[] types, Object... args) throws Exception {
        Method m = o.getClass().getDeclaredMethod(name, types); m.setAccessible(true); return m.invoke(o, args);
    }
    static void configure(Object o, JsonNode rules) throws Exception {
        if (rules == null) return;
        for (Iterator<String> it = rules.fieldNames(); it.hasNext();) {
            String key = it.next();
            StringBuilder setter = new StringBuilder("set");
            for (String part : key.split("_")) setter.append(Character.toUpperCase(part.charAt(0))).append(part.substring(1));
            for (Method m : o.getClass().getMethods()) {
                if (!m.getName().equals(setter.toString()) || m.getParameterCount() != 1) continue;
                Class<?> t = m.getParameterTypes()[0]; JsonNode v = rules.get(key);
                if (t == double.class) m.invoke(o, v.asDouble());
                else if (t == int.class) m.invoke(o, v.asInt());
                else if (t == long.class) m.invoke(o, v.asLong());
                else if (t == boolean.class) m.invoke(o, v.asBoolean());
            }
        }
    }
    static List<Map<String,Object>> run(JsonNode input) throws Exception {
        GameProperties defaults = new GameProperties(); configure(defaults, input.get("rules"));
        SecurityProperties security = new SecurityProperties(); configure(security, input.get("rules"));
        List<Team> teams = new ArrayList<>();
        for (int i=0; i<input.path("balances").size(); i++) {
            Team t = new Team(); id(t, i); t.setName("team"+i); t.setBalance(input.get("balances").get(i).asLong()); teams.add(t);
        }
        List<Store> stores = new ArrayList<>(); List<ShelfInventory> inventory = new ArrayList<>(); List<StorePricing> prices = new ArrayList<>();
        for (JsonNode s : input.get("stores")) {
            Store store = new Store(); id(store, stores.size()); store.setName("store"+stores.size());
            store.setOwner(s.get("owner").asInt() < 0 ? null : teams.get(s.get("owner").asInt()));
            store.setShelfCapacity(s.get("capacity").asInt()); store.setCurrentRating(s.get("rating").asDouble()); stores.add(store);
            ShelfInventory inv = new ShelfInventory(); inv.setStore(store); inv.setProductCategory("PRODUCE"); inv.setQualityTier("STANDARD"); inv.setQuantity(s.get("stock").asInt()); inventory.add(inv);
            StorePricing p = new StorePricing(); p.setStore(store); p.setProductCategory("PRODUCE"); p.setQualityTier("STANDARD"); p.setPrice(s.get("price").asLong()); prices.add(p);
        }
        List<Zone> zones = new ArrayList<>();
        for (JsonNode z : input.get("zones")) {
            Zone zone = new Zone(); id(zone, zones.size()); zone.setName("zone"+zones.size()); zone.setPopulation(z.get("population").asInt());
            for (JsonNode sid : z.get("stores")) zone.getStores().add(stores.get(sid.asInt())); zones.add(zone);
        }
        List<Supplier> suppliers = new ArrayList<>();
        for (JsonNode s : input.get("suppliers")) {
            Supplier supplier = new Supplier(); id(supplier, suppliers.size()); supplier.setName("supplier"+suppliers.size());
            supplier.setProductCategory("PRODUCE"); supplier.setQualityTier("STANDARD");
            supplier.setPricePerUnit(s.get("price").asLong()); supplier.setCapacityPerTick(s.get("capacity").asInt()); suppliers.add(supplier);
        }
        List<SupplierContract> contracts = new ArrayList<>();
        var invRepo = mock(ShelfInventoryRepository.class);
        when(invRepo.findByStoreId(anyLong())).thenAnswer(a -> List.of(inventory.get(((Long)a.getArgument(0)).intValue())));
        when(invRepo.findByStoreIdIn(anyList())).thenAnswer(a -> inventory.stream().filter(i -> ((List<?>)a.getArgument(0)).contains(i.getStore().getId())).toList());
        when(invRepo.sumQuantityByStoreId(anyLong())).thenAnswer(a -> inventory.get(((Long)a.getArgument(0)).intValue()).getQuantity());
        when(invRepo.findByStoreIdAndProductCategoryAndQualityTier(anyLong(), anyString(), anyString())).thenAnswer(a -> Optional.of(inventory.get(((Long)a.getArgument(0)).intValue())));
        var supplierRepo = mock(SupplierRepository.class);
        when(supplierRepo.findAll()).thenReturn(suppliers);
        when(supplierRepo.findById(anyLong())).thenAnswer(a -> Optional.of(suppliers.get(((Long)a.getArgument(0)).intValue())));
        var storeRepo = mock(StoreRepository.class);
        when(storeRepo.findById(anyLong())).thenAnswer(a -> Optional.of(stores.get(((Long)a.getArgument(0)).intValue())));
        when(storeRepo.findByOwnerId(anyLong())).thenAnswer(a -> stores.stream().filter(s -> s.getOwner()!=null && s.getOwner().getId().equals(a.getArgument(0))).toList());
        var zoneRepo = mock(ZoneRepository.class); when(zoneRepo.findAllWithStores()).thenReturn(zones);
        var priceRepo = mock(StorePricingRepository.class); when(priceRepo.findByStoreIdIn(anyList())).thenReturn(prices);
        var transactionRepo = mock(TransactionRepository.class);
        var teamRepo = mock(TeamRepository.class);
        when(teamRepo.debitIfAffordable(anyLong(), anyLong())).thenAnswer(a -> {
            Team t=teams.get(((Long)a.getArgument(0)).intValue()); long amount=a.getArgument(1);
            if(t.getBalance()<amount) return 0; t.setBalance(t.getBalance()-amount); return 1;
        });
        doAnswer(a -> {Team t=teams.get(((Long)a.getArgument(0)).intValue()); long amount=a.getArgument(1); t.setBalance(t.getBalance()+amount); t.setTotalRevenue(t.getTotalRevenue()+amount); return null;}).when(teamRepo).addRevenue(anyLong(), anyLong());
        doAnswer(a -> {Team t=teams.get(((Long)a.getArgument(0)).intValue()); long amount=a.getArgument(1); t.setBalance(t.getBalance()+amount); return null;}).when(teamRepo).adjustBalance(anyLong(), anyLong());
        var contractRepo = mock(SupplierContractRepository.class);
        when(contractRepo.findByStatus(any())).thenAnswer(a -> contracts.stream().filter(c -> c.getStatus()==a.getArgument(0)).toList());
        when(contractRepo.findByTeamIdAndStatusIn(anyLong(), anyList())).thenAnswer(a -> contracts.stream().filter(c -> c.getTeam().getId().equals(a.getArgument(0)) && ((List<?>)a.getArgument(1)).contains(c.getStatus())).toList());
        when(contractRepo.countByTeamId(anyLong())).thenAnswer(a -> contracts.stream().filter(c -> c.getTeam().getId().equals(a.getArgument(0))).count());
        when(contractRepo.countByTeamIdAndStatusIn(anyLong(), anyList())).thenAnswer(a -> contracts.stream().filter(c -> c.getTeam().getId().equals(a.getArgument(0)) && ((List<?>)a.getArgument(1)).contains(c.getStatus())).count());
        when(contractRepo.save(any(SupplierContract.class))).thenAnswer(a -> {SupplierContract c=a.getArgument(0); if(c.getId()==null){id(c,contracts.size()+1);contracts.add(c);} return c;});
        when(contractRepo.findById(anyLong())).thenAnswer(a -> Optional.of(contracts.get(((Long)a.getArgument(0)).intValue()-1)));
        when(contractRepo.activateIfQueued(anyLong(), anyLong())).thenAnswer(a -> {SupplierContract c=contracts.get(((Long)a.getArgument(0)).intValue()-1); c.setStatus(ContractStatus.ACTIVE); c.setStartTick(a.getArgument(1)); return 1;});
        when(contractRepo.expireQueuedIfDue(anyLong(), anyLong())).thenAnswer(a -> {contracts.get(((Long)a.getArgument(0)).intValue()-1).setStatus(ContractStatus.EXPIRED);return 1;});
        when(contractRepo.expireIfActive(anyLong())).thenAnswer(a -> {contracts.get(((Long)a.getArgument(0)).intValue()-1).setStatus(ContractStatus.EXPIRED);return 1;});
        when(contractRepo.cancelIfCancellable(anyLong(), anyLong())).thenAnswer(a -> {contracts.get(((Long)a.getArgument(0)).intValue()-1).setStatus(ContractStatus.CANCELLED);return 1;});
        long[] tick = {0};
        var state = mock(GameStateService.class);
        when(state.getPhase()).thenReturn(GamePhase.PLAYING);
        when(state.getCurrentTick()).thenAnswer(a -> tick[0]);
        when(state.getPlayingTicks()).thenReturn(input.get("playing_ticks").asLong());
        var sse = mock(SseService.class);
        var scoring = new ScoringService(invRepo, contractRepo, supplierRepo, storeRepo, state, defaults);
        var service = new ContractService(contractRepo, supplierRepo, storeRepo, teamRepo, state, defaults, null, sse, security);
        var engine = new SimulationEngine(invRepo, contractRepo, supplierRepo, storeRepo, zoneRepo, transactionRepo, priceRepo,
                                         state, sse, scoring, teamRepo, null, defaults, null, Clock.systemUTC(), null);
        List<Map<String,Object>> snapshots = new ArrayList<>();
        for (JsonNode actions : input.get("actions")) {
            List<Object> outcomes = new ArrayList<>();
            for (JsonNode action : actions) {
                String kind=action.get("kind").asText();
                try {
                    if (kind.equals("price")) {prices.get(action.get("store").asInt()).setPrice(action.get("price").asLong());outcomes.add(true);}
                    if (kind.equals("sign")) {
                        SupplierContract c=service.submitContract(teams.get(action.get("team").asInt()), action.get("supplier").asLong(), action.get("store").asLong(), action.get("qty").asInt(), action.get("price").asLong(), action.get("duration").asInt()); outcomes.add(c.getId());
                    }
                    if (kind.equals("cancel")) {
                        Team team=teams.get(action.get("team").asInt());long before=team.getBalance();service.cancelContract(team,action.get("contract").asLong());outcomes.add(team.getBalance()-before);
                    }
                } catch (IllegalArgumentException | IllegalStateException rejected) {outcomes.add(null);}
            }
            tick[0]++;
            List<SupplierContract> active=contracts.stream().filter(c -> c.getStatus()==ContractStatus.ACTIVE).toList();
            call(engine,"processDeliveries",new Class<?>[]{List.class,long.class},active,tick[0]);
            call(engine,"processSupplierQueue",new Class<?>[]{long.class},tick[0]);
            call(engine,"expireContracts",new Class<?>[]{List.class,long.class},active,tick[0]);
            call(engine,"simulateShopping",new Class<?>[]{long.class,Game.class},tick[0],null);
            Map<String,Object> snap=new LinkedHashMap<>();
            snap.put("outcomes",outcomes);snap.put("balance",teams.stream().map(Team::getBalance).toList());
            snap.put("stock",inventory.stream().map(ShelfInventory::getQuantity).toList());snap.put("rating",stores.stream().map(Store::getCurrentRating).toList());
            snap.put("capacity",suppliers.stream().map(Supplier::getUsedCapacity).toList());snap.put("net_worth",teams.stream().map(scoring::computeScore).toList());
            snap.put("contracts",contracts.stream().map(c -> Arrays.asList(c.getId(),c.getStatus().name(),c.getStartTick(),c.getEndTick())).toList());
            snapshots.add(snap);
        }
        return snapshots;
    }
    static Map<String,Object> auction(JsonNode input) throws Exception {
        GameProperties defaults=new GameProperties();
        Game game=new Game(); game.setAuctionStrategy(AuctionStrategy.valueOf(input.get("strategy").asText()));
        game.setAuctionMaxStoresPerTeam(input.get("max_stores").asInt()); game.setAuctionMinBid(1); game.setAuctionMaxBid(1000000);
        game.setAuctionRoundDurationSeconds(10); game.setAuctionBidCooldownMs(500);
        List<Team> teams=new ArrayList<>(); List<Store> stores=new ArrayList<>(); List<AuctionRound> rounds=new ArrayList<>();
        for(int i=0;i<2;i++) {
            Team t=new Team();id(t,i);t.setName("team"+i);t.setBalance(input.get("balance").asLong());teams.add(t);
            Store store=new Store();id(store,i);store.setName("store"+i);stores.add(store);
            AuctionRound r=new AuctionRound();id(r,i+1);r.setStore(store);r.setGame(game);r.setBatchIndex(0);
            r.setStatus(i==0 || game.getAuctionStrategy()==AuctionStrategy.ZONE_PARALLEL ? AuctionRoundStatus.OPEN : AuctionRoundStatus.PENDING);
            r.setStartTime(Instant.EPOCH);r.setEndTime(Instant.ofEpochMilli(10000));rounds.add(r);
        }
        long[] now={0}; GamePhase[] phase={GamePhase.AUCTION};
        var state=mock(GameStateService.class);when(state.getPhase()).thenAnswer(a->phase[0]);when(state.getActiveGame()).thenReturn(game);when(state.isParticipant(anyLong())).thenReturn(true);
        Clock clock=mock(Clock.class);when(clock.instant()).thenAnswer(a->Instant.ofEpochMilli(now[0]));
        var lifecycle=mock(GameLifecycle.class);
        Constructor<AuctionBidLimiter> ctor=AuctionBidLimiter.class.getDeclaredConstructor(GameStateService.class,GameProperties.class,GameLifecycle.class,java.util.function.LongSupplier.class);
        ctor.setAccessible(true);var limiter=ctor.newInstance(state,defaults,lifecycle,(java.util.function.LongSupplier)()->now[0]*1000000);
        var roundRepo=mock(AuctionRoundRepository.class);
        when(roundRepo.findByStatus(any())).thenAnswer(a->rounds.stream().filter(r->r.getStatus()==a.getArgument(0)).toList());
        when(roundRepo.findFirstByStatusOrderByIdAsc(any())).thenAnswer(a->rounds.stream().filter(r->r.getStatus()==a.getArgument(0)).findFirst());
        when(roundRepo.findByIdAndStatus(anyLong(),any())).thenAnswer(a->rounds.stream().filter(r->r.getId().equals(a.getArgument(0)) && r.getStatus()==a.getArgument(1)).findFirst());
        when(roundRepo.findOpenByIdForUpdate(anyLong())).thenAnswer(a->rounds.stream().filter(r->r.getId().equals(a.getArgument(0)) && r.getStatus()==AuctionRoundStatus.OPEN).findFirst());
        List<AuctionBid> bids=new ArrayList<>();var bidRepo=mock(AuctionBidRepository.class);
        Comparator<AuctionBid> ordering=Comparator.comparingLong(AuctionBid::getAmount).reversed().thenComparing(AuctionBid::getTimestamp);
        when(bidRepo.findFirstByRoundIdOrderByAmountDescTimestampAsc(anyLong())).thenAnswer(a->bids.stream().filter(b->b.getRound().getId().equals(a.getArgument(0))).sorted(ordering).findFirst());
        when(bidRepo.findByRoundIdOrderByAmountDescTimestampAsc(anyLong())).thenAnswer(a->bids.stream().filter(b->b.getRound().getId().equals(a.getArgument(0))).sorted(ordering).toList());
        when(bidRepo.save(any(AuctionBid.class))).thenAnswer(a->{AuctionBid b=a.getArgument(0);bids.add(b);return b;});
        var teamRepo=mock(TeamRepository.class);
        when(teamRepo.findBalanceById(anyLong())).thenAnswer(a->Optional.of(teams.get(((Long)a.getArgument(0)).intValue()).getBalance()));
        when(teamRepo.debitIfAffordable(anyLong(),anyLong())).thenAnswer(a->{Team t=teams.get(((Long)a.getArgument(0)).intValue());long amount=a.getArgument(1);if(t.getBalance()<amount)return 0;t.setBalance(t.getBalance()-amount);return 1;});
        var storeRepo=mock(StoreRepository.class);
        when(storeRepo.findByOwnerId(anyLong())).thenAnswer(a->stores.stream().filter(st->st.getOwner()!=null && st.getOwner().getId().equals(a.getArgument(0))).toList());
        var zoneRepo=mock(ZoneRepository.class);when(zoneRepo.findByStoreId(anyLong())).thenReturn(List.of());
        var service=new AuctionService(roundRepo,bidRepo,teamRepo,storeRepo,state,defaults,clock,mock(SseService.class),zoneRepo);
        List<String> outcomes=new ArrayList<>();long nextPoll=250;
        for(JsonNode action:input.get("actions")) {
            if(action.get("kind").asText().equals("bid")) {
                long team=action.get("team").asLong();
                if(limiter.retryAfterMs(team)>0) {outcomes.add("BID_RATE_LIMITED");continue;}
                try {service.placeBid(teams.get((int)team),action.get("round").asLong(),action.get("amount").asLong());outcomes.add("ACCEPTED");}
                catch(GameRuleException ex){outcomes.add(ex.getCode());}
            } else {
                long target=now[0]+action.get("ms").asLong();
                while(phase[0]==GamePhase.AUCTION && nextPoll<=target) {
                    now[0]=nextPoll;nextPoll+=250;
                    var open=service.getOpenRounds();
                    if(!open.isEmpty() && open.stream().allMatch(r->!clock.instant().isBefore(r.getEndTime()))) {
                        service.openNextRound();
                        if(rounds.stream().allMatch(r->r.getStatus()==AuctionRoundStatus.CLOSED))phase[0]=GamePhase.PLAYING;
                    }
                }
                now[0]=target;
            }
        }
        return Map.of("outcomes",outcomes,"balance",teams.stream().map(Team::getBalance).toList(),
                      "rounds",rounds.stream().map(r->Arrays.asList(r.getStatus().name(),r.getWinnerTeam()==null?null:r.getWinnerTeam().getId(),r.getWinningBid(),r.getWinOutcome())).toList());
    }
    public static void main(String[] args) throws Exception {
        try (BufferedReader in=new BufferedReader(new InputStreamReader(System.in))) {
            for(String line; (line=in.readLine())!=null;) System.out.println("PARITY:"+JSON.writeValueAsString(JSON.readTree(line).has("auction") ? auction(JSON.readTree(line)) : run(JSON.readTree(line))));
        }
    }
}
