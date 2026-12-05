# 06 — Champion: integrarea findings-urilor 01–05 + ablație

Autor: agentul integrator. Cod: `research/strategy/scripts/champion/` (importă `tournament/` al agentului 05,
nu îl modifică). Motor: `sim-ref` (validat față de Java). Setări implicite: harta Default (8 zone,
24 magazine, 7 furnizori), 100k cash, max 2 magazine, licitație SEQUENTIAL, runde de 10 s, T=50 ticks
dacă nu e specificat altfel. Toate comparațiile sunt **pereche** (common random numbers: aceleași seed-uri,
probe-ul stă pe același loc din câmp) ⇒ CI = media(Δ) ± 1.96·sd/√n.

**Ponderare (fapt nou de la critic C):** competiția reală are ~20 de echipe, 3 runde punctate însumate,
iar clasamentul sortează întâi după *cea mai proastă* clasificare din cele 3 runde ⇒ **un singur DNQ e
catastrofal**. De aceea verdictele de mai jos se bazează pe celulele cu **20 de echipe** (200 jocuri/celulă);
8/16/24 sunt secundare. Pentru 3 runde, `P(cel puțin un DNQ) = 1 − (1 − p)^3` (p = 2% ⇒ 6%, p = 4% ⇒ 12%).

---

## 0. TL;DR

RESULTS_TLDR

---

## 1. Ce modelează simulatorul (verificat) și ce nu

`python -m champion.verify_mechanics` (rezultat în `results/verify.txt`, toate PASS):

| Mecanică (doc 04) | sim-ref / harness | Verificare |
|---|---|---|
| Lag de activare: contract semnat la tick c livrează din c+2 | DA | contract la tick 0 ⇒ stoc 0 la tick 1, 7 la tick 2 |
| D−1 livrări (D=5 ⇒ 4) | DA | 28 = 4 × 7 |
| Refund over-count `remaining = D − (tick − startTick)` | DA | 3×22 D5 anulat după tick 4 ⇒ **106** (identic cu H1a live) |
| Coadă: `offeredPrice` desc, apoi FIFO pe id (global, între echipe) | DA | prețuri egale ⇒ id mic ACTIVE; ofertă +1 sare coada |
| Overflow de raft (livrarea plafonată, excesul pierdut) | DA | stoc = shelf (310) |
| Reînnoire pe același furnizor cere 2q un tick (activare înainte de expirare) | DA | al doilea contract rămâne QUEUED |
| Cancel eliberează capacitatea imediat | DA | contractul din coadă se activează la tick-ul următor |
| Contracte trimise la tick 0 (imediat după ultimul CLOSED) | DA (`on_playing_start`) | toggle `tick0` |
| Ordinea submit-ului în același tick între echipe | **NU** în harness (ordine aleatoare) | **modelat de mine**: `ChampGame` pune echipele cu `fast=True` primele (toggle `fast`) |
| SSE licitație cuantizat la 250 ms, cooldown 500 ms, deadline fix | DA (harness pe ceas virtual) | latență 30–150 ms ± 25 ms (model, nu măsurătoare) |
| Scor final: cash + 18·stoc + valoare de cancel a contractelor vii | DA | — |
| Latența reală a rețelei de competiție, boții reali | NU | arhetipuri ipotetice (doc 05) |

Limitări rămase: (a) rivalii „smart” din harness folosesc `Operator`-ul agentului 05 (fără refund cycle,
premium 1, cancel QUEUED după 1 tick) — câștigul nostru din PLAYING e măsurat contra lor; în câmpurile
`copy_*` rivalii rulează chiar champion-ul; (b) prețul rivalilor nu e reconstruit (tracker-ul din doc 05
nu e folosit de champion: ablația pricing arată că nivelul contează mai mult decât reacția); (c) ZONE_PARALLEL
nu e testat aici (doar SEQUENTIAL, modul implicit).

---

## 2. Design-ul champion-ului (pseudo-cod)

Fișier: `champion/champ.py` — `Champion` (licitație, moștenește `Adaptive` din doc 05), `ChampOperator`
(PLAYING, scris de la zero), `ChampGame` (ordine `fast`). Fiecare componentă are un toggle în `DEFAULT`;
variantele de ablație sunt în `VARIANTS`.

```text
CONFIG (DEFAULT, după ablație)
  bid_mode=snipe, snipe_ms=450, patience=1.0, shade=0.6, reserve=15k/slot (30k pt 2 magazine)
  dnq_safety=on, scarcity=storeless_all, margin_rounds=2, secure_frac=0.65, snipe_bid=secure_cap
  selection=marginal, price=pstar, shield=on, undercut=off
  premium=+1 (plafonat la lista furnizorului următor), buffer=1.03, fast=on, tick0=on, headroom=25%
  cycle=on, endgame=on

AUCTION (la fiecare snapshot SSE, doar în ultimele snipe_ms înainte de deadline)
  V(s)      = 8.5 · clienți_marginali(s) · 0.96·T
              clienți_marginali = Σ_zone pop_z · (cota_după − cota_înainte),
              rivali așteptați în zonă = magazine deja deținute + p_own · magazine încă nelicitate,
              p_own = sloturi_libere_totale / magazine_rămase       (zones[].storeIds)
  V_alt     = valoarea celui de-al (sloturi_rivali_activi + sloturile_mele)-lea magazin rămas (dacă oferta > cererea)
  patient   = max(cheap_floor, 0.6 · (V − V_alt)), plafonat la cash − 15k·sloturi_libere
  dacă am 0 magazine:
     cerere_rivali = numărul rivalilor FĂRĂ magazin (toți, activi sau nu)          # scarcity=storeless_all
     dacă magazine_rămase_după_runda < cerere_rivali + 2:                           # regula DNQ
         cap = max(patient, min(cash, 0.65 · V));  securing = true
  cap = min(cap, max_balanță_rival_cu_sloturi + 1, cash)                            # plafon richest+1 (E3)
  la deadline − 450 ms: dacă nu conduc și cap > high:
         bid = securing ? cap : min(cap, high + max(8%·high+50, ...))               # sealed când securizez
PLAYING (după fiecare tick t; la t = 0 imediat după ultimul CLOSED)
  1. anulează QUEUED trimise înainte de t (refund 80%, furnizorul e evitat 2 tick-uri)
  2. refund cycle: anulează fiecare ACTIVE cu endTick − 1 == t și endTick ≤ N − 1
  3. per magazin:
       c_eff   = (listă_min + 1) · (D − 1.6)/(D − 2)            # cost cu cancel-cycle (1.133× la D=5)
       p*      = argmax_p (p − c_eff) · min(willing(p), raft)  # ≈ (R + c)/2 = 43–44
       dacă t ≥ N−1: p = argmax cu c = 18 (stocul rămas valorează 18), nimic semnat
       W       = willing(p*) din rating-uri publice + populații (rotunjire Java)
       shield  : stoc + livrări(t+1) == 0 ⇒ preț = ceil(R) = 66; < W ⇒ preț de golire
       supply  : țintă/tick = ceil(1.03 · W); proiecție livrări (contractele de anulat livrează până la endTick−1);
                 gol la t+2 ⇒ alege durata cu cost/unitate util minim:
                    ciclu (t+d ≤ N−1): livrări t+2..t+d−1, refund 0.8·2 tick-uri
                    tail  (t+d > N)  : livrări până la N, restul evaluat la valoarea de cancel ⇒ d = N − t + 1
                 durata cea mai ieftină pe care cash-ul o poate prefinanța (jocuri lungi)
                 split pe furnizori, cel mai ieftin întâi, capacitate vizibilă − 25% − cozile mele,
                 ofertă = listă + 1 (≤ lista următorului furnizor)
  4. ordinea: champion-ul trimite primul după evenimentul tick (FIFO la ofertă egală)
```

---

RESULTS_BODY
