# Antrenare pe regulile SpiceRush

Simulatorul v2 urmează [lmarsanu/SpiceRush](https://github.com/lmarsanu/SpiceRush/tree/1144c9b17402ff915b6285eb0aecfedd45bafaf0), commit `1144c9b17402ff915b6285eb0aecfedd45bafaf0`.
Experimentul rămâne separat de botul live din `bot/cmd/bot`.

## Pornire pe laptopul lui Victor

Din rădăcina acestui repository, cu Python 3.10+:

```sh
python3 -m venv bot/training/.venv
. bot/training/.venv/bin/activate
pip install -r bot/training/requirements.txt
python -m unittest discover -s bot/training/tests -v
python -m bot.training.train --config bot/training/configs/smoke.yaml
```

Harta implicită se citește din checkout-ul `../SpiceRush/game-server/src/main/resources/config`.
Pentru instalare nouă:

```sh
git clone https://github.com/lmarsanu/SpiceRush.git ../SpiceRush
git -C ../SpiceRush checkout 1144c9b17402ff915b6285eb0aecfedd45bafaf0
```

Nu schimba automat checkout-ul unui coleg care are modificări; folosește un director separat și `SPICERUSH_CONFIG_DIR` sau `game.map_path`.

Checkpoint-urile vechi sunt incompatibile: observațiile și licitațiile s-au schimbat.
Pornește antrenarea v2 fără `--resume`; fișierele vechi nu sunt șterse.

```sh
python -m bot.training.train --config bot/training/configs/default.yaml
python -m bot.training.eval --checkpoint bot/training/checkpoints/latest.pt --episodes 50
```

Configurația implicită reproduce presetul local: 50 tick-uri, licitații de 10 secunde,
cu decizii la 500 ms virtuale. Nu se așteaptă în timp real. `smoke.yaml` folosește
runde de 1 secundă, acceptate de server, și doar două actualizări pentru verificarea buclei.
Un smoke test reușit nu demonstrează profit sau convergență.

## Reguli și observații

- Oferte succesive, minimul legal (inclusiv 1), respingerea ofertelor egale și a supralicitării propriei oferte, deadline strict, cooldown per echipă inclusiv pentru încercări respinse.
- `SEQUENTIAL` și `ZONE_PARALLEL`: grupare pe zone, deduplicare, unire grupuri singleton, ordonare după oferta maximă și momentul ei, adjudecare cu oferte de rezervă când liderul nu mai are bani sau locuri.
- Rotunjire Java, repartizarea stocului prin resturi întregi, cerere elastică și rating comun magazinului.
- Plata integrală a contractelor, activare înaintea eliberării capacității contractelor expirate, prima livrare în tick-ul următor activării, pierderea surplusului, penalizare și limite de contracte configurabile.
- Scorul este numerar + stoc evaluat la furnizorul cel mai ieftin + valoarea recuperabilă a contractelor. Clasificarea DNS/DNQ/DSQ este separată; evaluarea raportează și câte episoade sunt calificate.
- Observații: harta și legăturile magazin–zonă, ofertele și deadline-urile publice, stoc/preț propriu, capacitate furnizori, cantități active/în așteptare și termene agregate pe magazin/furnizor pentru contractele proprii. Contractele individuale ale rivalilor rămân private.

`game.rules` acceptă câmpurile din `simulator/rules.py`: inclusiv parametrii de cerere,
rating, durata maximă și penalizarea contractelor, limitele de magazine/oferte,
vizibilitate și bugete de contracte. Folosește valorile organizatorului pentru concurs.
`game.playing_ticks`, `game.starting_balance` și `game.auction_decision_ms` sunt separate.

`game.map_path` poate indica directorul YAML al serverului sau un JSON cu:
`{"state": <GET /game/state>, "stores": [<GET /stores/{id} pentru fiecare magazin>], "suppliers": <GET /suppliers>}`.
ID-urile externe sunt păstrate și normalizate intern; capacitățile lipsă nu sunt ghicite.
Motorul acceptă hărți de dimensiuni diferite. Encoderul neuronal actual este limitat la
24 magazine, 8 zone, 7 furnizori și maximum 2 magazine proprii: depășirea produce o eroare explicită, nu trunchiere.

Checkpoint-urile includ versiunea simulatorului/observațiilor, sursa, configurația,
dimensiunile acțiunilor și amprenta hărții. Evaluarea încarcă setările salvate.
Reluarea cere aceeași hartă și aceleași setări de joc; un learning rate nou este aplicat
și după restaurarea optimizerului. Pool-ul self-play și stările RNG se recreează la reluare,
deci aceasta nu este o continuare identică bit cu bit.

## Verificare față de Java

Cu JDK 25+ și Maven pe PATH:

```sh
python -m bot.training.reference_validate --upstream ../SpiceRush
```

Opțional: `--mvn /cale/catre/mvn`. Scriptul verifică commit-ul și sursele nemodificate,
compilează serverul original și un adaptor temporar, apoi execută serviciile Java originale
cu repository-uri în memorie. Nu modifică sursele serverului și nu pornește un meci extern.

Acoperire verificată: 24 scenarii economice × 20 tick-uri, comparând fiecare tick
(bani, stoc, rating, capacitate, contracte, anulări și net worth), plus 4 scenarii
cu `AuctionService` și `AuctionBidLimiter` (supralicitare, cooldown, fonduri, limite,
timestamp și adjudecare de rezervă). Banii și stocul trebuie să coincidă exact;
toleranța pentru rating este `1e-10`. Testele Python acoperă suplimentar limitele,
rotunjirile, deadline între poll-uri, gruparea zonelor și confidențialitatea observațiilor.

Limite explicite: comparația este la nivelul serviciilor, nu HTTP/SSE sau concurență în
baza de date. Nu simulează latența rețelei ori autentificarea. Ordinea magazinelor din
licitația secvențială nu este garantată de setul Java; este randomizată cu seed în
antrenare și injectabilă prin `auction_order` pentru replay. Contractele cu oferte egale
folosesc ordinea ID-urilor, ca interogarea scoped a serverului. Deciziile de preț și
aprovizionare ale politicii rămân discretizate și luate o dată per tick; regulile motorului
acceptă acțiuni directe mai fine. Fidelitatea regulilor nu garantează profitul politicii.
