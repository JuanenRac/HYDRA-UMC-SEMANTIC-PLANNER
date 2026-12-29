<!-- =============================================================================
HYDRA-UMC-SEMANTIC-PLANNER - Rule-based mission planner and semantic error recovery
Copyright (C) JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/HYDRA_UMC_BANNER.svg" alt="HYDRA-UMC-SEMANTIC-PLANNER banner" width="100%">
</p>

# 🧭 HYDRA-UMC-SEMANTIC-PLANNER

<p align="center"><a href="README.md">🇺🇸 English</a> | <a href="README_spa.md">🇪🇸 Español</a> | 🇫🇷 <b>Français</b> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | <a href="README_por.md">🇵🇹 Português</a></p>

### 🧠 Planificateur de mission à base de règles et système de récupération logique (LLM prévu)

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Tests-581%20passing-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Version-0.2.4-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Maturity-functional-0F6CBD.svg" alt="Maturity">
</p>

---

**Vérification d'honnêteté - ce qui fonctionne réellement aujourd'hui :** le vocabulaire fermé de primitives (`primitives.py`), la décomposition de tâches à base de règles (`decompose.py`), la récupération sémantique d'erreurs à base de règles sur une table fixe de codes d'erreur MCU (`recovery.py`), le validateur de préconditions qui refuse un plan mal formé plutôt que de le laisser passer (`validation.py`), et la surface JSON/HTTP `http.server` de la stdlib exposant cette même logique (`api.py` : `POST /decompose`, `POST /recover`, `GET /stats`) sont réels et testés (581 tests, `pytest`), y compris un test de fuzzing qui exécute `decompose_goal()` contre des centaines d'objectifs aléatoires/invalides avec une graine fixe et vérifie qu'il ne plante jamais ni ne renvoie de plan mal formé. Ce qui n'est PAS encore réel : il n'y a aucun LLM local nulle part dans ce code - `decompose.py` est de la correspondance de motifs/gabarits regex sur un petit vocabulaire d'objectifs fixe (assembler/pick-and-place/inspecter), pas de la compréhension du langage, et cela n'a jamais tourné contre un véritable module Hailo-10 (cet environnement n'en possède pas). Les puces « Agentic Workflow » et « Hailo-10 Optimized » ci-dessous sont explicitement marquées `(planned)` dans ce même README - elles décrivent le remplacement éventuel du noyau actuel à base de règles de `decompose_goal()`, pas quelque chose qui existe aujourd'hui. Voir `CHANGELOG.md` pour ce qui a déjà été livré exactement, et la FEUILLE DE ROUTE ci-dessous pour ce qui reste ouvert.

**Limites connues du planificateur à règles :** un objectif nié ou annulé (« ne pas ... », « jamais ... »), qui correspond à plus d'un modèle, sans objet ou de plus de 512 caractères ne produit aucun plan. L'objet est lu dans les mots qui suivent le verbe, pas à la fin de la phrase. Une décomposition est une proposition, pas un ordre : `POST /decompose` répond `executable: false` avec une empreinte, le coût estimé et une explication lisible, et `POST /release` (ou `release_for_execution()`) recalcule le coût et l'explication à partir du plan et vérifie l'empreinte de l'approbation avant que quoi que ce soit puisse être exécuté. L'approbation n'est pas encore signée : elle nomme une personne mais n'est pas un justificatif. `FailureContext.attempt` fait escalader vers un opérateur les récupérations `TIMEOUT` et `GRIP_LOST_SEAL` après 1 et 3 tentatives automatiques.

---

> **État de la sûreté et de la cybersécurité :** cet écosystème n'est pas un système de sécurité certifié. Il n'existe pas encore de chaîne d'E-STOP matérielle, ni de limites ou de verrouillages imposés par le firmware; des commandes de mouvement n'ont déplacé de vraies machines que sur une imprimante 3D et une machine de placement (pick and place), pas sur une CNC ni un laser, et aucun arrêt ici n'est une fonction de sécurité ; les images de firmware sont contrôlées par CRC-32 et une signature Ed25519, et une compilation de version refuse les clés de développement publiées (les chargeurs d'URTC derrière le relais n'utilisent plus de clé partagée : la carte principale vérifie un enregistrement Ed25519 contre une table de clés publiques, et une carte d'extension n'installe une image que si la carte principale lui a confirmé cette image exacte) ; TLS et TLS mutuel sont optionnels et désactivés par défaut ; aucune carte propre n'a encore été assemblée ni testée. Lisez la [base de sécurité](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md) et le [modèle de menaces](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md) avant de vous fier à une affirmation d'ici pour la sécurité d'une personne.

---

## 📋 En un coup d'œil

| | |
|---|---|
| Version | `0.2.4` |
| Maturité | Fonctionnel |
| Tests | 581 (`python -m pytest -q tests`) |
| Technologie | Python / local LLM (Llama-3 class) |
| Cible | Le Raspberry Pi CM5 d'une cellule HYDRA-UMC |
| Sur matériel réel | Sans objet : rien ici ne s'exécute sur du matériel |

**Aller à :** [Présentation](#-présentation) · [Architecture](#-architecture) · [Sécurité et protection](#-sécurité-et-protection) · [Configuration](#-configuration) · [Démarrage rapide](#-démarrage-rapide) · [Tests](#-tests) · [Structure du dépôt](#-structure-du-dépôt) · [Projets liés](#-projets-liés)

## 🚦 État du projet

Chaque ligne est une partie de ce dépôt et le feu dit où elle en est aujourd'hui. Elle est écrite d'après ce que le dépôt peut montrer (tests, compilations, exécutions), pas d'après ce qui est prévu.

🟢 Fait et vérifié · 🟡 Fonctionne, avec des limites connues · 🟠 À moitié fait ou pas encore vérifié · 🔴 Pas fait ou ne fonctionne pas · ⚪ Sans objet

| Domaine | État | Ce que cela veut dire ici |
|---|---|---|
| Logiciel | 🟡 | Fonctionne pour son usage principal ; la vérification d'honnêteté de ce README liste ce qui manque encore |
| Tests | 🟢 | 581 tests automatiques, exécutés à chaque modification |
| Matériel réel | ⚪ | Sans objet : rien ici ne s'exécute sur du matériel |
| Interface et protocoles | 🟡 | Les routes ou les messages proposés sont documentés et testés avec un client ; tous les clients ne les ont pas encore utilisés |
| Intégration | 🟡 | Il fonctionne avec les autres services sur le banc d'essai CM5 et ses messages suivent les contrats partagés du SDK |
| Sécurité | 🟡 | Le contrôle d'accès, les limites d'entrée ou les signatures sont implémentés et testés sur un ordinateur ; personne hors du projet ne les a relus |
| Déploiement | 🟡 | Installé comme service sur le banc d'essai CM5 avec son installeur et son unité ; redémarré à chaque mise à jour |
| Exploitation | 🟡 | Expose /metrics au format texte de Prometheus avec un résumé de santé ; pas encore relié à un tableau de supervision |
| Mises à jour | 🟡 | Mis à jour par HYDRA-UMC-UPDATER (trains signés, sauvegardes et retour arrière testés sur un ordinateur) |
| Planification | 🟠 | Le planificateur fonctionne sur des scènes simulées et des objectifs scriptés ; il n'a jamais planifié pour un vrai robot |
| Documentation | 🟢 | README en huit langues, vérifié par rapport au manifeste à chaque modification |

## 🎯 Présentation

**HYDRA-UMC-SEMANTIC-PLANNER** est l'« orchestrateur logique » du nœud Cognitive AI. Il utilise des LLM locaux (Large Language Models) pour décomposer des objectifs complexes en primitives robotiques exploitables.

Il gère l'ambiguïté de haut niveau et permet la récupération d'erreurs sémantiques : si une tâche échoue (ex : « la pince à vide a perdu son étanchéité »), le planificateur raisonne sur la cause et décide d'augmenter la pression, de réessayer ou de changer pour un outil mécanique.

### Caractéristiques principales :
* 🧩 **Décomposition des tâches (v0) :** Décomposition réelle à base de règles d'un petit vocabulaire d'objectifs connus (ex : « assembler un circuit imprimé ») en commandes robotiques séquentielles. *(implémenté comme de vraies règles de modèle - pas encore un LLM ; voir BUILD ET EXÉCUTION ci-dessous)*
* 🛡️ **Récupération sémantique (v0) :** Recherche réelle à base de règles depuis des codes d'erreur MCU structurés vers une action de récupération. *(implémenté comme une véritable table explicite sur un vocabulaire de codes connu ; les codes inconnus escaladent toujours vers un humain)*
* ✅ **Validation des préconditions :** Chaque plan décomposé est vérifié par rapport à ce dont chaque primitive réelle a réellement besoin avant d'être transmis - un plan qui échoue est refusé, jamais transmis silencieusement comme prêt à l'exécution. Un catalogue optionnel et réel de capacités déclarées pour le robot/la cellule cible (`capabilities` dans `validate_plan()`/`POST /decompose`) détecte aussi une étape bien formée pour une primitive que ce robot n'a jamais déclaré prendre en charge. *(implémenté)*
* ✅ **État de la pince le long du plan :** le plan est parcouru avec une pince symbolique (vide au départ) : un GRIP alors qu'elle tient déjà quelque chose, et un RELEASE sans rien tenir ou d'autre chose que ce qui est tenu, sont des erreurs du plan à leur étape, trouvées avant que rien ne bouge. Un plan peut finir en tenant sa cible. Les paramètres d'une étape sont en lecture seule et hachables (`Params`) : un plan ne peut plus être modifié après avoir été proposé. *(implémenté)*
* 🌐 **API JSON/HTTP (v0.0.8) :** la sous-commande `serve` expose exactement la même logique que `decompose`/`recover` via un `http.server` de la stdlib (`POST /decompose`, `POST /recover`, `GET /stats`) pour les appelants autres que la CLI - loopback uniquement par défaut, comme l'unité `systemd/hydra-umc-semantic-planner.service`. Voir [`docs/CLI_REFERENCE.md`](docs/CLI_REFERENCE.md) pour chaque commande, flag et code de sortie réel, et [`docs/RECOVERY_CONTRACT.md`](docs/RECOVERY_CONTRACT.md) pour le vocabulaire public complet des codes d'erreur.
* 🎲 **Déterministe et testé par propriétés :** `decompose_goal()` est prouvé déterministe (même objectif, même plan, toujours) et testé par fuzzing contre des centaines d'objectifs aléatoires/invalides - ne plante jamais, ne renvoie jamais de plan malformé. *(implémenté)*
* 🤖 **Flux de travail agentique :** Fonctionne comme un agent local capable d'interroger l'état du système et les outils. *(prévu)*
* ⚡ **Optimisé pour Hailo-10 :** Exploite 40 TOPS pour un raisonnement rapide en plusieurs étapes. *(prévu - nécessite le vrai LLM local)*
* 👨‍👩‍👧 **Enfant du Cognitive AI Node :** Fonctionne comme l'un des
  quatre services frères sous [HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)
  (aux côtés de VLA-Engine, Voice-UI et Docs-QA), partageant l'image
  HydraOS et les poids de modèles de son parent au lieu de conserver ses
  propres copies.
* 📦 **Versionnage compteur kilométrique :** La version de `pyproject.toml` n'est augmentée que par la commande `bump` explicite (`python tools/hydra_project_tool.py bump`, qui exécute `bump_version.py`) - compiler ne la change jamais.
* 🩺 **Un `GET /health` uniforme, fermé par défaut :** `serve --health-open` (ou `HYDRA_UMC_SEMANTIC_PLANNER_HEALTH_OPEN=1`) fait répondre le service à `GET /health` par `{"status": "ok", "service": ..., "version": ...}`, le même corps dans chaque service de la famille ; sans l'interrupteur la route répond `404` comme une route inexistante. Un appelant hors loopback doit présenter le jeton bearer du service, et le corps ne contient ni chemin, ni configuration, ni secret.
* 🪪 **L'identité de HYDRA-UMC-SERVER, désactivée par défaut :** `serve --identity-key-file FICHIER` (ou `HYDRA_UMC_SEMANTIC_PLANNER_IDENTITY_KEY_FILE=FICHIER`) fait accepter au service le jeton signé que le serveur émet à la connexion, en plus de son propre jeton : un lecteur peut consulter mais pas modifier, et une requête sans justificatif est refusée même en loopback. Sans l'interrupteur, rien ne change.

## 🧩 Rôle dans HYDRA-UMC

**HYDRA-UMC-SEMANTIC-PLANNER** transforme un objectif de haut niveau en un plan fait d'un vocabulaire fermé de primitives du robot et propose une reprise quand une étape échoue. Aujourd'hui il est fondé sur des règles, pas sur un modèle de langage ; un plan n'est qu'une proposition tant qu'une personne nommée n'a pas approuvé ce plan exact.

> **Plateforme :** là où ce README dit CM5, il s'agit du banc pilote qui fonctionne aujourd'hui ; la plateforme visée par HYDRA-UMC est un NVIDIA Jetson Orin NX 16 Go, une conception ni construite ni testée.

## 🏛️ Architecture

<p align="center">
  <img src="images/architecture.svg" alt="HYDRA-UMC-SEMANTIC-PLANNER architecture" width="100%">
</p>

<details>
<summary>Version texte du diagramme (Mermaid)</summary>

```mermaid
flowchart TB
    GOAL["Objectif de haut niveau"] --> LLM["LLM Sémantique (Hailo-10)"]
    LLM --> SUB["Génération de sous-tâches"]
    SUB --> EXEC["Exécution (Orchestrateur)"]
    EXEC -- Échec --> FB["Contexte d'erreur"]
    FB --> LLM
    LLM --> REC["Stratégie de récupération"]
    REC --> EXEC
```

</details>

### ARCHITECTURE & DÉCISIONS DE CONCEPTION

Ce dépôt est un **enfant** de la famille Cognitive AI Node - son parent,
[HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE),
détient l'image HydraOS partagée et les poids de modèles quantifiés, et
relie ce service dans son `docker-compose.yml` aux côtés de ses trois
frères (VLA-Engine, Voice-UI, Docs-QA) :

* **Pourquoi cet enfant n'a pas de matériel/firmware/`os/`/`models/`
  propres.** Il fonctionne entièrement sur le module CM5 + Hailo-10 M.2
  déjà détenu par le parent - centraliser les poids de modèles et
  l'image HydraOS à un seul endroit évite quatre copies divergentes de
  plusieurs gigaoctets au sein de la famille.
* **Pourquoi une structure `src/`.** Sépare le paquet installable
  (`hydra_umc_semantic_planner`) de l'outillage à la racine du dépôt
  (`bump_version.py`), conformément au reste des projets Python de
  l'écosystème.
* **Pourquoi le point d'entrée se contentait au départ d'afficher
  identité/version/rôle.** L'étape d'échafaudage a prouvé que le paquet
  s'installe, se compile et s'importe correctement - sur la version
  Python cible réelle - avant l'ajout d'une vraie logique de
  planification/récupération basée sur LLM, isolant ce travail ultérieur
  des préoccupations d'empaquetage. `main.py` s'est depuis enrichi de
  vraies sous-commandes `decompose`/`recover`/`serve` (voir COMPILATION
  ET EXÉCUTION ci-dessous) - que `run.sh` sans argument continue de
  n'afficher qu'identité/version/rôle est intentionnel (une vérification
  rapide « le paquet s'est-il bien installé »), pas le signe que la CLI
  elle-même serait toujours une coquille vide.
* **Comment cela s'intègre dans le reste de l'écosystème.** Ce
  planificateur est le cœur décisionnel du Cognitive AI Node : il
  consomme l'intention de son frère HYDRA-UMC-VOICE-UI et les jetons
  d'action de son frère HYDRA-UMC-VLA-ENGINE, et envoie les décisions de
  mission résultantes en aval vers HYDRA-UMC-ORCHESTRATOR pour
  exécution physique.
* **Pourquoi `decompose.py` est de vraies règles regex, pas un LLM
  local.** Un petit vocabulaire réel d'objectifs (assembler/pick-and-
  place/inspecter) est entièrement et honnêtement couvert par des règles
  aujourd'hui - le même raisonnement que le vrai index TF-IDF du frère
  HYDRA-UMC-DOCS-QA plutôt qu'un modèle d'embeddings : un noyau réel et
  testable maintenant, qu'un futur planificateur basé sur LLM pourra
  remplacer derrière le même contrat `decompose_goal()`.
* **Pourquoi les codes d'erreur de `recovery.py` correspondent au contrat
  public de récupération.** `INVALID_STATE`/`OUT_OF_RANGE`/
  `ESTOP_ACTIVE`/`TOOL_INCOMPATIBLE`/`TIMEOUT`/`UNSUPPORTED` sont les
  vraies erreurs structurées que cet adaptateur est conçu pour renvoyer
  - une logique de récupération construite dès aujourd'hui contre ce
  vrai vocabulaire reste valide une fois l'adaptateur lui-même en place,
  au lieu d'inventer une taxonomie d'erreurs parallèle qu'il faudrait
  réconcilier plus tard.
* **Pourquoi `ESTOP_ACTIVE`/`UNSUPPORTED`/les codes inconnus escaladent
  toujours vers un humain.** Conforme à la règle de sécurité de tout
  l'écosystème selon laquelle les couches IA, UI et cloud ne remplacent
  jamais une condition de sécurité physique - ce planificateur propose
  une action de récupération, il ne lève jamais un E-STOP ni ne devine
  face à une erreur qu'il ne reconnaît pas.
* **Pourquoi `validation.py` existe alors que les vrais modèles de
  `decompose.py` ne produisent jamais réellement de plan invalide.**
  Un modèle fixe peut garantir des paramètres bien formés par
  construction - un futur planificateur basé sur LLM ne le peut pas.
  `validate_plan()` est le contrat réel et explicite que ce
  planificateur devrait respecter, vérifié ici et maintenant contre le
  seul planificateur qui existe aujourd'hui, afin que le contrat
  lui-même soit prouvé correct avant que quelque chose de plus
  difficile n'ait à le respecter.
* **Pourquoi `decompose_goal()` est testé par fuzzing avec une graine
  aléatoire fixe plutôt qu'avec `hypothesis`.** Ce projet (comme le
  reste de l'écosystème) reste exclusivement basé sur la bibliothèque
  standard - une boucle reproductible et à graine fixe de
  `random.Random` sur des centaines d'objectifs synthétiques obtient
  la même propriété réelle (ne plante jamais, ne renvoie jamais de
  plan malformé) sans ajouter de nouvelle dépendance.

**Un plan comme Operation.** `POST /decompose` répond aussi avec `operation` : la proposition exprimée comme l'Operation commune du SDK (`kind` `execute_plan`, `status` `received`, le `target` et la `priority` de la requête, les étapes, l'objectif et l'empreinte dans `params` ; le même plan donne le même `operation_id`). C'est la forme que l'orchestrateur et le répartiteur de tâches prennent comme mission ou comme tâche. Elle ne libère rien : `executable` reste `false` jusqu'à `POST /release`.

## 🖼️ Captures d'écran

Capturées sur un banc d'essai avec des données d'exemple fictives et sans installation réelle derrière.

<p align="center">
  <img src="images/screenshots/decompose.png" alt="Plan et reprise" width="100%">
</p>

<p align="center"><em>Un objectif découpé en étapes, et que faire quand une étape dépasse son délai.</em></p>

## 🔒 Sécurité et protection

Les approbations sont signées par défaut : `serve` a besoin de `plan_approval.key_file` et `plan_approval.robot_id` (ou de `--approval-key-file FICHIER --robot-id ROBOT`) et fait exiger à `POST /release` `robot_id`, `issued_at_ms`, `expires_at_ms` et une `signature` HMAC-SHA256 (ou Ed25519 si `plan_approval.algorithm` vaut `Ed25519`) portant sur l'empreinte du plan, l'approbateur, le robot et une fenêtre de temps d'une heure au plus ; une approbation non signée, altérée, expirée ou destinée à un autre robot ne libère rien ; `sign-approval` produit les champs. La clé (au moins 16 octets) se trouve dans un fichier de l'installation, jamais dans le dépôt ; `plan_approval.require_signed` à `false` est un interrupteur réservé au développement. L'approbation est aussi donnée par une personne connectée : avec l'identité de HYDRA-UMC-SERVER (`--identity-key-file`), `POST /release` exige le jeton signé d'un opérateur ou d'un administrateur et `approved_by` doit être cette personne ; sans la clé, toute libération est refusée avec la raison. `plan_approval.require_identity` à `false` l'assouplit (un banc sans le SERVER). Un administrateur peut le changer pendant l'exécution (`GET`/`POST /settings`, avec confirmation pour l'assouplir) et STUDIO affiche l'interrupteur.

## ⚙️ Configuration

Simulation de plans (désactivée par défaut) : avec `plan_simulation.enabled` à `true` dans le fichier de configuration, `POST /plan/simulate` vérifie une liste d'étapes par rapport à des contraintes déclarées (boîte de l'espace de travail, catalogue de positions, robots disponibles, durée maximale par étape et par plan, ressources qu'une seule étape peut tenir à la fois, ordre des dépendances, pince de chaque robot) et la déroule sur une horloge simulée. Elle répond par un verdict qui liste CHAQUE règle enfreinte avec son étape, sa valeur et sa limite et, quand il y en a une, une suggestion déterministe ; elle n'exécute ni ne libère jamais rien, et une entrée qu'elle ne comprend pas donne un 400, jamais un « accepté ». Interrupteur éteint, la route répond 404 comme avant. Voir `docs/PLAN_SIMULATION.md`.

Porte de sécurité avant la libération (désactivée par défaut) : avec `safety_gate.enabled` à `true`, `POST /release` demande aussi à HYDRA-UMC-SAFETY-ZONES son dernier verdict (`GET /state`) et ne libère rien s'il n'est pas READY, récent (`max_age_ms`) et, par défaut, signé (`require_signature`, `algorithm`, `key_file`). Elle échoue fermée : un service de sécurité qui ne répond pas, une réponse qui n'est pas un verdict, un verdict ancien, non signé, falsifié ou rejoué et tout état autre que READY empêchent la libération du plan, avec le motif ; l'approbation de la personne reste nécessaire. Intents vocaux (désactivé par défaut) : avec `voice_intents.enabled` à `true`, `POST /voice/intent` reçoit un intent déjà analysé par HYDRA-UMC-VOICE-UI et, pour `start_mission`, cherche la mission dans `voice_intents.mission_goals` ; l'objectif suit alors le chemin de `POST /decompose` et la réponse est une proposition qui a encore besoin de `POST /release`. `stop` et `status` ne deviennent jamais des plans. Interrupteurs éteints, les deux se comportent comme avant. Toutes les valeurs sont dans `configs/semantic-planner.json`.

Planification symbolique (désactivée par défaut) : avec `symbolic_planner.enabled` à `true`, l'objectif compris par les règles devient un petit problème PDDL-lite (préconditions, préconditions niées, effets d'ajout et de suppression) et `decompose_goal()` tire ses étapes d'une recherche en largeur déterministe bornée par `max_nodes` et `max_plan_length` ; le plan est rejoué depuis l'état initial et écarté si une précondition casse. Il ne fait que proposer : la validation, l'empreinte et l'approbation de la personne dans `POST /release` ne changent pas, et s'il ne trouve rien la réponse est un échec, jamais le gabarit. Mémoire des reprises (désactivée par défaut) : avec `failure_memory.enabled` à `true`, `POST /recover/outcome` enregistre comment s'est terminée une reprise proposée (composant, code d'erreur, action, SUCCESS ou FAILURE, et rien d'autre : jamais le texte libre d'une panne) dans une mémoire bornée par `max_entries` et `ttl_s` ; une action qui a échoué `min_failures` fois sans jamais réussir devient `ESCALATE_TO_OPERATOR`. La mémoire ne peut que rendre une reprise plus prudente. Toutes les valeurs sont dans `configs/semantic-planner.json`.

Profil de déploiement et développement (porte de sécurité) : le fichier général `configs/semantic-planner.json` garde `safety_gate.enabled` à `false`, donc un planificateur lancé à la main pour développer se comporte comme toujours. Le profil `configs/deploy-cm5.json`, que l'unité systemd choisit par `HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`, ACTIVE la porte : un plan n'est libéré que tant que HYDRA-UMC-SAFETY-ZONES répond par un verdict frais, READY et correctement signé, et la clé de vérification est lue dans un fichier hors du dépôt (`/etc/hydra-umc/safety-state.key`, jamais affichée). Avec `safety_gate.start_without_key` à `true` (le profil le fait), un fichier de clé absent ou inutilisable n'empêche pas le démarrage : `/decompose` et les propositions continuent de fonctionner et `POST /release` refuse en donnant le motif. Export de la mémoire (désactivé par défaut) : avec `failure_memory.export.enabled` à `true`, chaque résultat enregistré est envoyé à un HYDRA-UMC-DATALAKE local (`POST /ingest/batch`, type `recovery_outcome`, champ `composant/code_erreur/action`, valeur 1 ou 0 ; rien d'autre ne quitte la machine) par un fil propre, avec file bornée et nouvelles tentatives bornées ; au démarrage, la mémoire relit les échecs que le lac de données conserve (`load_on_start`), valide chaque enregistrement et ignore les corrompus, de sorte qu'un rechargement ne peut que rendre une reprise plus prudente. Un lac de données hors de cette machine exige `token_file` et https, ou `allow_plaintext` choisi exprès.

Documentation d'un code d'erreur (désactivée par défaut) : avec `docs_qa.enabled` à `true`, `POST /recover` répond aussi un bloc `documentation` avec ce que HYDRA-UMC-DOCS-QA dit du code d'erreur (`GET /error?code=`), avec sa citation. C'est un conseil pour la personne qui lit la proposition : l'action et la raison n'en dépendent jamais, et si DOCS-QA est arrêté, lent ou ne connaît pas le code, le bloc indique `unavailable` ou `not_found`. Seule l'adresse configurée est contactée (loopback sauf si `docs_qa.allow_remote` vaut `true`, sans identifiants dans l'adresse, sans suivre de redirection), la réponse est de taille limitée et nettoyée des caractères de contrôle, et le jeton est lu depuis `docs_qa.token_file`.

## 🚀 Démarrage rapide

Nécessite Python 3.10 ou plus récent.

```bash
./build.sh  # Linux, macOS (build.bat on Windows)
./run.sh decompose "assemble the pcb"
./run.sh recover --component gripper --error-code TIMEOUT
./run.sh serve --port 8110
```

## 🧪 Tests

581 tests automatiques s'exécutent avec `python -m pytest -q tests`. Ils n'ont besoin ni de matériel ni de rien en dehors de cette machine.

La CI exécute `HYDRA_UMC_CI=1 python tools/ci_validate.py`, qui vérifie le manifeste, les documents, les huit README et les images.

## 🏗️ Compilation et publication

Nécessite Python >= 3.10.

```bash
# Linux / macOS / Git Bash
./build.sh   # crée .venv, installe le paquet (éditable), vérifie l'import
./run.sh     # exécute le point d'entrée

# Windows (cmd)
build.bat
run.bat
```

`build.sh`/`build.bat` ne changent jamais la version (seule `python tools/hydra_project_tool.py bump` la fait monter), et
exécutent la vraie suite de tests (`pytest tests/`). Sortie attendue
d'un `run.sh` sans argument :

```text
HYDRA-UMC-SEMANTIC-PLANNER v0.2.4
Semantic Planner (Hailo-10) - decomposes high-level goals into robotic primitives and recovers from execution failures.
```

Les vraies sous-commandes décomposent un objectif ou proposent une
récupération :

```bash
./run.sh decompose "assemble the pcb"
./run.sh recover --component gripper --error-code GRIP_LOST_SEAL --detail "vacuum gripper lost seal"

# Windows
run.bat decompose "assemble the pcb"
run.bat recover --component gripper --error-code GRIP_LOST_SEAL --detail "vacuum gripper lost seal"
```

Chaque plan réel décomposé est vérifié par rapport aux vraies
préconditions de `validation.py` avant d'être affiché. Les modèles
propres à `decompose.py` réussissent toujours ; un plan en échec
serait refusé à la place :

```text
Plan for: "broken" FAILED precondition validation:
  step 1 (GRIP): missing required param 'target'
```

La même logique `decompose`/`recover` est aussi accessible en HTTP, pour les appelants autres que la CLI :

```bash
./run.sh serve --addr 127.0.0.1 --port 8109
# dans un autre terminal :
curl -s -X POST http://127.0.0.1:8109/decompose -d '{"goal": "assemble the pcb"}'
```

Voir [`docs/CLI_REFERENCE.md`](docs/CLI_REFERENCE.md) pour la référence complète des commandes, flags et codes de sortie, et [`docs/RECOVERY_CONTRACT.md`](docs/RECOVERY_CONTRACT.md) pour le vocabulaire public des codes d'erreur de récupération.

### 🩺 Dépannage

* **`python : commande introuvable` / le build échoue à l'étape 1.**
  Nécessite Python >= 3.10 dans le `PATH`. Sous Windows, installez-le
  depuis [python.org](https://python.org) et cochez "Add to PATH" lors de
  l'installation ; sous Linux/macOS, c'est généralement `python3`.
* **`build.sh` n'arrive pas à activer le venv.** `python3 -m venv .venv`
  place le script d'activation à un emplacement différent selon la
  plateforme : `.venv/bin/activate` sous Linux/macOS,
  `.venv/Scripts/activate` sous Windows (également pour un venv Python
  Windows utilisé depuis Git Bash). `build.sh` vérifie déjà les deux
  chemins - si cela échoue toujours, supprimez `.venv/` et relancez
  `./build.sh` pour le reconstruire entièrement.
* **`pip install -e .` échoue.** Généralement dû à un `.venv/` obsolète.
  Supprimez le dossier `.venv/` et relancez `./build.sh`/`build.bat` pour
  le recréer.
* **`import OK` ne s'affiche jamais.** Signifie que `python -c "import
  hydra_umc_semantic_planner"` a lui-même échoué - relancez avec le venv
  actif pour voir la vraie trace d'erreur.

## 📂 Structure du dépôt

<p align="center">
  <img src="images/repository-structure.svg" alt="Repository structure of HYDRA-UMC-SEMANTIC-PLANNER" width="100%">
</p>

<details>
<summary>Version texte de l'arborescence</summary>

```text
HYDRA-UMC-SEMANTIC-PLANNER/
├── src/hydra_umc_semantic_planner/   code source
│   ├── __init__.py                   Description et version du paquet
│   ├── primitives.py                 Vrai vocabulaire fermé de primitives de commande robot
│   ├── decompose.py                  Décomposition réelle de tâches à base de règles
│   ├── recovery.py                   Récupération sémantique réelle d'erreurs à base de règles
│   ├── validation.py                 Validation réelle des préconditions sur un Plan décomposé
│   ├── api.py                        Surface JSON/HTTP simple (http.server de stdlib) sur decompose/recover
│   ├── main.py                       Point d'entrée + sous-commandes réelles `decompose`/`recover`
│   └── approval.py                   Ce qui doit être vrai avant qu'un plan puisse atteindre une couche d'exécution
├── tests/                            Tests réels : décomposition, récupération, validation, api, tests de propriétés, CLI de bout en bout
├── docs/                             Documentation et base de connaissances
├── images/                           Bannière et captures du README
├── configs/                          configuration de la politique de récupération
├── systemd/                          unité de service
├── tools/                            outils du projet et vérifications de la CI
├── .github/                          workflow de CI et modèles de tickets
├── pyproject.toml                    Métadonnées du paquet (version à incrément type compteur kilométrique)
├── bump_version.py                   Incrément de version façon compteur kilométrique (lancé seulement par la commande `bump` explicite)
├── bump_manifest_version.py          Synchronise la version de hydra-umc.project.json avec la version native (--sync)
├── build.sh / build.bat              Crée le venv, installe (avec extras dev), exécute les tests, vérifie l'import
├── run.sh / run.bat                  Exécute le point d'entrée (transmet les arguments, ex. `decompose`)
├── CHANGELOG.md                      ce qui a changé à chaque version
├── Dockerfile                        image de conteneur
├── build-test.sh                     vérification de build sans modification
├── hydra-umc.project.json            manifeste : version, maturité, famille
└── test.sh                           lance les tests
```

</details>

## 🗺️ Feuille de route et limites connues

**Limites connues aujourd'hui**

* **Phase 1 :** Déploiement du moteur VLA et traitement des entrées multimodales sur Hailo-10.
* **Phase 2 :** Intégration du planificateur sémantique avec des modèles de comportement en essaim et une mémoire à long terme.
* **Phase 3 :** Exécution locale à faible latence de l'interface vocale et suppression du bruit industriel.
* **Phase 4 :** Coordination multi-agents pour la décomposition d'objectifs partagés et optimisation de la récupération sémantique.

## 🌍 Langues

Ce README et les documents du dépôt existent en huit langues : anglais, espagnol, allemand, français, italien, japonais, chinois et portugais (Portugal). Ils sont écrits ensemble et la CI vérifie que les huit fichiers ont les mêmes sections et les mêmes liens. Ce dépôt n'a ni écran ni catalogue de messages propre, il n'y a donc aucune chaîne d'interface à traduire.

## 🔗 Projets liés

Ce projet fait partie de l'écosystème robotique HYDRA-UMC du même auteur (JuanenRac / Electro Hobby 3D). Bon à savoir, car une demande pourrait en réalité concerner l'un de ceux-ci plutôt que ce dépôt.

**Projet Parent**
- **[HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)** — hub d'intégration pour le pipeline cognitif Hailo-10 (orchestration LLM/VLA/voix) ; le parent dont ce dépôt est une étape ou un consommateur spécifique, au sein de son propre pipeline cognitif.

**Projets Frères** — les autres étapes/consommateurs du propre pipeline cognitif Hailo-10 de HYDRA-UMC-COGNITIVE-NODE
- **[HYDRA-UMC-VOICE-UI](https://github.com/JuanenRac/HYDRA-UMC-VOICE-UI)** — vrai front-end vocal (VAD + analyseur d'intention) avec un relais Watch borné et soumis à confirmation.
- **[HYDRA-UMC-VLA-ENGINE](https://github.com/JuanenRac/HYDRA-UMC-VLA-ENGINE)** — vrai encodage/décodage de jetons d'action et génération de trajectoire pour un modèle Vision-Language-Action.
- **[HYDRA-UMC-DOCS-QA](https://github.com/JuanenRac/HYDRA-UMC-DOCS-QA)** — vraie recherche documentaire TF-IDF (bibliothèque standard uniquement) sur les propres documents Markdown de cet écosystème.
- **[HYDRA-UMC-LOCAL-TECHNICIAN](https://github.com/JuanenRac/HYDRA-UMC-LOCAL-TECHNICIAN)** — technicien de maintenance IA local et à portes de politique pour l'écosystème lui-même - observe, diagnostique et propose des corrections ; les deux niveaux de risque les plus élevés ne sont délibérément pas encore implémentés.

**Directement Liés**
- **[HYDRA-UMC-ORCHESTRATOR](https://github.com/JuanenRac/HYDRA-UMC-ORCHESTRATOR)** — hub d'intégration avec un vrai contrat de rapport de santé gRPC/Protobuf et une machine à états de mission ; reçoit les propres décisions de mission de ce planificateur.

**Fait Également Partie de l'Écosystème**

*Matériel & Plateforme de Base*
- **[HYDRA-UMC](https://github.com/JuanenRac/HYDRA-UMC)** — la conception de la carte mère du bras robotique : hôte NVIDIA Jetson Orin NX + STM32H757 double cœur (la CM5 reste le banc pilote), destinée à coordonner jusqu'à 8 bras-outils via CAN-OTA/SPI-OTA (firmware à un stade précoce ; aucune carte assemblée pour l'instant).
- **[HYDRA-UMC-OS](https://github.com/JuanenRac/HYDRA-UMC-OS)** — couche produit reproductible sur Raspberry Pi OS pour le CM5 : agent en lecture seule, config/profils validés, provisionnement WiFi de premier contact.
- **[HYDRA-UMC-SDK](https://github.com/JuanenRac/HYDRA-UMC-SDK)** — le contrat JSON-Schema partagé et la barrière logicielle de contrôle des jobs contre laquelle chaque bridge valide ses commandes (pas une fonction de sécurité certifiée).
- **[HYDRA-UMC-CONNECTOR-HUB](https://github.com/JuanenRac/HYDRA-UMC-CONNECTOR-HUB)** — registre déclaratif et validateur de manifestes d'adaptateur pour les connecteurs de machines externes ; étend la propre idée de contrat du SDK aux machines externes sans remplacer les projets de passerelle industrielle.

*Backend Central & Clients*
- **[HYDRA-UMC-SERVER](https://github.com/JuanenRac/HYDRA-UMC-SERVER)** — le vrai backend headless (REST/WebSocket) auquel parle réellement chaque client de contrôle.
- **[HYDRA-UMC-STUDIO](https://github.com/JuanenRac/HYDRA-UMC-STUDIO)** — tableau de bord de contrôle web avec visualisation 3D multi-robot en temps réel.
- **[HYDRA-UMC-SUITE](https://github.com/JuanenRac/HYDRA-UMC-SUITE)** — centre de commande d'essaim de bureau (PySide6) pour plusieurs serveurs à la fois, empaqueté en exécutable autonome.
- **[HYDRA-UMC-ANDROID-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-ANDROID-CONTROL)** — application de contrôle Android native avec connexion biométrique et un compagnon Wear OS jumelé.
- **[HYDRA-UMC-IOS-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-IOS-CONTROL)** — application de contrôle iOS/iPadOS (SwiftUI) avec synchronisation WebSocket en temps réel.
- **[HYDRA-UMC-DSI](https://github.com/JuanenRac/HYDRA-UMC-DSI)** — interface tactile native pour l'écran tactile DSI 7" embarqué, intégrée directement sur le CM5.
- **[HYDRA-UMC-EDITOR-URDF](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-URDF)** — créateur/éditeur graphique de bureau pour URDF qui envoie les modèles terminés vers le propre catalogue de STUDIO.
- **[HYDRA-UMC-EDITOR-STL](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-STL)** — éditeur de bureau de modèles STL, transformant/remplaçant/retirant/ajoutant de vraies pièces dans le même catalogue de modèles qu'édite aussi HYDRA-UMC-EDITOR-URDF.
- **[HYDRA-UMC-BRIDGE-AMR](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-AMR)** — frontière de coordination pour les flottes AGV/AMR via un éditeur MQTT VDA 5050 (testé uniquement contre une flotte émulée).
- **[HYDRA-UMC-BRIDGE-CNC](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-CNC)** — coordinateur haut niveau pour cellules CNC avec accès au statut/octets de contrôle GRBL (testé uniquement contre un émulateur).
- **[HYDRA-UMC-BRIDGE-DROIDS](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-DROIDS)** — frontière de coordination pour droïdes à pattes/humanoïdes, avec un émetteur de commandes Boston Dynamics Spot (testé uniquement contre un émulateur).
- **[HYDRA-UMC-BRIDGE-LASER](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-LASER)** — coordinateur de cellules laser lisant 3 signaux GPIO de clé/enceinte/verrouillage (testé uniquement contre une puce simulée ; il ne peut ni armer ni tirer un laser).
- **[HYDRA-UMC-BRIDGE-OPENPNP](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-OPENPNP)** — coordinateur haut niveau sûr pour le flux de cartes du pick-and-place OpenPnP.
- **[HYDRA-UMC-BRIDGE-PRINTER3D](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-PRINTER3D)** — frontière de coordination sûre pour imprimantes 3D Moonraker/Klipper, avec de vraies commandes de tâche contrôlées.
- **[HYDRA-UMC-BRIDGE-ROS2](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-ROS2)** — coordinateur avec un transport ROS 2 rclpy à importation paresseuse (pas encore exécuté contre une installation ROS 2).
- **[HYDRA-UMC-BRIDGE-UAV](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-UAV)** — frontière de coordination pour UAV équipés de caméra, avec un émetteur de commandes MAVLink (testé uniquement contre un émulateur).

*Plateforme d'Outils URTC*
- **[URTC](https://github.com/JuanenRac/URTC)** — firmware pour la carte physique Universal Robot Tool Controller, plus de 25 profils d'outil sur bus CAN.
- **[URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER)** — outil de bureau à interface graphique pour flasher les cartes URTC, CAN-OTA plus SWD/JTAG puce complète.
- **[URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER)** — outil de bureau de diagnostic CAN-bus en direct pour cartes URTC, un panneau par profil d'outil.
- **[URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO)** — alternative basée navigateur à URTC-TESTER via la Web Serial API, sans installation locale.
- **[URTC-GATEWAY](https://github.com/JuanenRac/URTC-GATEWAY)** — passerelle devant le bus CAN d'URTC : liste d'identifiants autorisés, limite de débit et clé de session ; logiciel testé sur ordinateur, pas encore sur un bus réel.

*Nœud IA de Vision (Hailo-8)*
- **[HYDRA-UMC-VISION-NODE](https://github.com/JuanenRac/HYDRA-UMC-VISION-NODE)** — hub d'intégration pour le pipeline de vision Hailo-8, avec une vraie vérification de disponibilité matérielle par étape.
- **[HYDRA-UMC-DETECTION-HEF](https://github.com/JuanenRac/HYDRA-UMC-DETECTION-HEF)** — registre réel de modèles compilés avec vérification de chargement sécurisé par architecture Hailo/checksum.
- **[HYDRA-UMC-VISION-STREAMER](https://github.com/JuanenRac/HYDRA-UMC-VISION-STREAMER)** — générateur réel de pipeline GStreamer + config MediaMTX, avec une vraie frontière d'intégration HailoRT.
- **[HYDRA-UMC-VISUAL-SERVOING-API](https://github.com/JuanenRac/HYDRA-UMC-VISUAL-SERVOING-API)** — loi de correction Position-Based Visual Servoing avec autorisation conditionnée à l'état de zone ; pas encore d'estimation de pose par caméra.
- **[HYDRA-UMC-SAFETY-ZONES](https://github.com/JuanenRac/HYDRA-UMC-SAFETY-ZONES)** — logique v0 de violation de zone, de fraîcheur de calibration et de demande d'E-STOP qui lit les positions d'objets dans un fichier ; aucun détecteur ne l'alimente et aucun E-STOP physique n'y est encore relié.

*Orchestration & Essaim*
- **[HYDRA-UMC-JOB-DISPATCHER](https://github.com/JuanenRac/HYDRA-UMC-JOB-DISPATCHER)** — vraie file de tâches basée sur la priorité avec déduplication, via une vraie API HTTP.
- **[HYDRA-UMC-NODE-HEALING](https://github.com/JuanenRac/HYDRA-UMC-NODE-HEALING)** — vrai chien de garde de santé de flotte basé sur gRPC, avec retry/backoff et détection d'incohérence d'identité.
- **[HYDRA-UMC-PATH-PLANNER-3D](https://github.com/JuanenRac/HYDRA-UMC-PATH-PLANNER-3D)** — vrai planificateur de trajectoire 3D basé sur RRT, avec vraie validation des collisions obstacle/espace de travail.
- **[HYDRA-UMC-SWARM-SYNC](https://github.com/JuanenRac/HYDRA-UMC-SWARM-SYNC)** — vraie synchronisation d'état CRDT LWW-Element-Map, testée par propriétés pour la convergence multi-cellule.

*Jumeau Numérique & Simulation*
- **[HYDRA-UMC-TWIN](https://github.com/JuanenRac/HYDRA-UMC-TWIN)** — hub d'intégration pour le moteur de jumeau numérique, avec un vrai contrat de synchronisation par compatibilité de version.
- **[HYDRA-UMC-HIL-BRIDGE](https://github.com/JuanenRac/HYDRA-UMC-HIL-BRIDGE)** — routeur hardware-in-the-loop avec un verrouillage logiciel de collision entre simulation et matériel réel (testé sans matériel réel).
- **[HYDRA-UMC-PHYSICS-REPLICA](https://github.com/JuanenRac/HYDRA-UMC-PHYSICS-REPLICA)** — vraie cinématique directe et validation des limites articulaires sur un vrai sous-ensemble URDF.
- **[HYDRA-UMC-SYNTHETIC-DATA-GEN](https://github.com/JuanenRac/HYDRA-UMC-SYNTHETIC-DATA-GEN)** — vrai générateur procédural de scènes 2D avec export d'annotations YOLO/COCO.

*Données & Analytique*
- **[HYDRA-UMC-DATALAKE](https://github.com/JuanenRac/HYDRA-UMC-DATALAKE)** — vrai magasin de séries temporelles basé sur sqlite3, avec une vraie API HTTP d'ingestion/requête.
- **[HYDRA-UMC-ANOMALY-DETECTOR](https://github.com/JuanenRac/HYDRA-UMC-ANOMALY-DETECTOR)** — vrai détecteur d'anomalies FFT + ligne de base statistique, avec surveillance de dérive.
- **[HYDRA-UMC-PRODUCTION-REPORTS](https://github.com/JuanenRac/HYDRA-UMC-PRODUCTION-REPORTS)** — vrai calcul OEE/disponibilité sur l'historique de DATALAKE, avec export CSV reproductible.
- **[HYDRA-UMC-TELEMETRY-COLLECTOR](https://github.com/JuanenRac/HYDRA-UMC-TELEMETRY-COLLECTOR)** — vrai pipeline d'ingestion CAN/WebSocket vers DATALAKE, avec déduplication par séquence.

*Passerelle Industrielle*
- **[HYDRA-UMC-GATEWAY-INDUSTRIAL](https://github.com/JuanenRac/HYDRA-UMC-GATEWAY-INDUSTRIAL)** — hub d'intégration relayant vers les protocoles industriels, avec une vraie couche de liste blanche de commandes/contre-pression.
- **[HYDRA-UMC-OPCUA-SERVER](https://github.com/JuanenRac/HYDRA-UMC-OPCUA-SERVER)** — vrai espace d'adressage OPC-UA, vérifié avec une vraie session client du protocole binaire.
- **[HYDRA-UMC-MQTT-BROKER](https://github.com/JuanenRac/HYDRA-UMC-MQTT-BROKER)** — vrai broker MQTT avec authentification par client optionnelle et ACL de sujets.
- **[HYDRA-UMC-MTCONNECT-ADAPTER](https://github.com/JuanenRac/HYDRA-UMC-MTCONNECT-ADAPTER)** — vrais points de terminaison XML MTConnect `/probe` et `/current`, avec sortie en mode dégradé.

*Outils Complémentaires & Opérations de l'Écosystème*
- **[HYDRA-UMC-DASHBOARD-AI](https://github.com/JuanenRac/HYDRA-UMC-DASHBOARD-AI)** — panneaux Smart Summaries et Anomaly Highlighting sur DATALAKE/ANOMALY-DETECTOR, avec un repli statistique honnête.
- **[HYDRA-UMC-TOOL-CLI](https://github.com/JuanenRac/HYDRA-UMC-TOOL-CLI)** — CLI de flotte avec un vrai contrat de codes de sortie stable, un vrai client en direct de la propre API de HYDRA-UMC-SERVER.
- **[HYDRA-UMC-WATCH](https://github.com/JuanenRac/HYDRA-UMC-WATCH)** — application compagnon WearOS avec des motifs d'alerte haptique et un relais vocal vers le téléphone jumelé (pas encore exécutée sur une montre physique).
- **[URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK)** — firmware pour un rack de montage de cartes avec décodage réel d'ID d'outil et logique de préchauffage Smart Idle.
- **[URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL)** — firmware plus un vrai compagnon de vision Python pour une tête d'outil d'inspection thermique/RGB.
- **[HYDRA-UMC-UPDATER](https://github.com/JuanenRac/HYDRA-UMC-UPDATER)** — outil administratif de bureau qui découvre, clone et met à jour chaque dépôt de cet écosystème.
- **[HYDRA-UMC-OS-REBUILDER](https://github.com/JuanenRac/HYDRA-UMC-OS-REBUILDER)** — outil de bureau Windows/Linux qui construit une image de la CM5 prête à graver, préchargée avec les versions les plus actuelles de l'écosystème, avec une configuration de premier démarrage Wi-Fi/utilisateur/SSH façon Raspberry Pi Imager.
- **[HYDRA-UMC-OPS-AGENT](https://github.com/JuanenRac/HYDRA-UMC-OPS-AGENT)** — coordinateur d'incidents de maintenance : un rôle edge à faible privilège collecte un instantané d'inventaire/santé assaini, un rôle control-plane le rend en lecture seule et demande à un fournisseur d'IA de suggérer un diagnostic - n'applique jamais de correctif ni ne déploie rien.
- **[HYDRA-UMC-DEV-SERVER](https://github.com/JuanenRac/HYDRA-UMC-DEV-SERVER)** — hôte de développement reproductible (Raspberry Pi 5 / CM5) qui héberge le code source de l'écosystème et exécute des tâches de compilation/test délimitées via une file d'attente durable ; un rôle de développement dédié, explicitement distinct d'un CM5 opérationnel.

## 📚 Documentation

Où lire la suite :

* [Base de sécurité de l'écosystème](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md)
* [Modèle de menaces de l'écosystème](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md)
* [Journal des modifications de ce dépôt](CHANGELOG.md)
* [Licence de ce dépôt](LICENSE.md)

## 🤝 Contribuer et communauté

* Avant une pull request, exécutez `HYDRA_UMC_CI=1 py -3 tools/ci_validate.py` (ou `HYDRA_UMC_CI=1 python3 tools/ci_validate.py`) : il doit afficher `CI_VALIDATION=PASS`. N'exécutez pas `build.sh` ni `build.bat` pour cette vérification ; compiler n'est pas vérifier.
* Les huit README sont écrits à partir d'une source unique dans HYDRA-UMC-DOCS ; ne les modifiez pas à la main. Changez la source et réécrivez-les avec `tools/make_readmes.py`.
* N'affirmez pas dans un README ce qui n'a pas tourné : écrivez « simulé » ou « non essayé sur matériel » quand c'est la vérité.
* Voir [CONTRIBUTING.md](CONTRIBUTING.md), le [code de conduite](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md) et [SUPPORT.md](SUPPORT.md).

## 👤 AUTEUR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LICENCE

GPL-3.0-or-later - [LICENSE](LICENSE).
