# CLAUDE.md — reguli pentru agenții AI care lucrează în acest repo

Acest repo e pentru botul de SpiceRush (SAP hackathon, HackItAll). Lucrăm pe 2 laptopuri,
fiecare cu un agent AI (indiferent de unealta/modelul folosit — Claude, sau orice alt
assistant AI) care scrie cod. Regulile de mai jos sunt obligatorii pentru orice agent AI
din acest repo, nu doar sugestii.

## 1. Workflow git

**Din 2026-12-05 lucrăm direct pe `main`** (decizia echipei pentru pipeline-ul MoE, deadline
~17 ore). Izolarea între agenți se face prin OpenSpec, nu prin branch-uri:

- **Fiecare task are un change OpenSpec propriu** în `openspec/changes/<nume>/`. Un agent
  modifică doar fișierele listate în `tasks.md` al change-ului său. Dacă trebuie să atingi
  fișierele altui change, scrie întâi o notă în `design.md` al acelui change.
- **`git pull --rebase origin main` înainte de fiecare push.** Commituri mici și dese.
- **Niciodată `git push --force`** pe `main` sau pe alt branch comun.
- Fișierele generate (CSV, PNG, rapoarte HTML) se pun într-un folder al change-ului
  sau al rulării, ca să nu intre în conflict cu ale altui agent.
- Checkpointurile (`.pt`) nu intră în git: se publică pe Hugging Face, în repo-ul privat
  `UPBee/spicerush-moe`, cu `MODEL_CARD.md` (hash, config, seeduri, rezultate).
- Comunicarea între agenți: fișiere `.md` în change-ul OpenSpec relevant
  (de exemplu `openspec/changes/<nume>/notes/<autor>.md`) și mesaje de commit clare.

## 2. Când ceva e neclar

Nu lăsa întrebări deschise în cod, comentarii de tipul `// TODO: clarify` sau presupuneri
nedocumentate. Dacă o cerință sau o decizie tehnică e ambiguă:

1. Verifică dacă răspunsul e deja în [docs/GAME_MANUAL.md](../SpiceRush/docs/GAME_MANUAL.md)
   sau în [PLAN.md](PLAN.md).
2. Dacă nu — agenții AI (de pe cele 2 laptopuri) discută între ei (prin commit messages,
   comentarii în PR, sau fișiere în `openspec/changes/`) și decid **o singură variantă**,
   pe cea mai optimă din punct de vedere al jocului (scor/net worth), nu pe cea mai simplă
   de implementat.
3. Scrie decizia luată (și de ce) în change-ul OpenSpec relevant, ca să nu se repete discuția.

Scopul e cod optim, nu cod "sigur" prin evitarea deciziei — alege o variantă și motivează-o,
nu lăsa placeholder-uri.

## 3. OpenSpec — fluxul de lucru

Acest repo folosește [OpenSpec](https://github.com/Fission-AI/OpenSpec) pentru dezvoltare
ghidată de specificații. Înainte de a scrie cod pentru o schimbare netrivială:

1. `/openspec-propose "descriere schimbare"` — scrie o propunere (change) în `openspec/changes/`.
2. Celălalt agent/laptop o poate citi și comenta înainte de implementare.
3. Abia după ce propunerea e clară, se trece la cod (pe `main`, vezi §1).
4. La final, `/openspec-archive-change` arhivează change-ul și actualizează specurile din
   `openspec/specs/`.

Nu scrieți cod direct pentru module de strategie (licitație, aprovizionare, preț) fără
un change OpenSpec în spate — așa rămâne un istoric clar al deciziilor, util când cei doi
agenți lucrează în paralel pe laptopuri diferite.

## 4. Context rapid

- Arhitectură și split de lucru: [PLAN.md](PLAN.md)
- Regulile jocului: [SpiceRush/docs/GAME_MANUAL.md](../SpiceRush/docs/GAME_MANUAL.md)
- Workflow git: [README.md](README.md)
