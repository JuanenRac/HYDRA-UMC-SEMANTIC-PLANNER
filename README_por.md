<!-- =============================================================================
HYDRA-UMC-SEMANTIC-PLANNER - Rule-based mission planner and semantic error recovery
Copyright (C) JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/HYDRA_UMC_BANNER.svg" alt="HYDRA-UMC-SEMANTIC-PLANNER banner" width="100%">
</p>

# 🧭 HYDRA-UMC-SEMANTIC-PLANNER

<p align="center"><a href="README.md">🇺🇸 English</a> | <a href="README_spa.md">🇪🇸 Español</a> | <a href="README_fra.md">🇫🇷 Français</a> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | 🇵🇹 <b>Português</b></p>

### 🧠 Planeador de missões baseado em regras e sistema de recuperação lógica (LLM previsto)

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Tests-581%20passing-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Version-0.2.4-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Maturity-functional-0F6CBD.svg" alt="Maturity">
</p>

---

**Verificação de honestidade - o que realmente funciona hoje:** o vocabulário fechado de primitivas (`primitives.py`), a decomposição de tarefas baseada em regras (`decompose.py`), a recuperação semântica de erros baseada em regras sobre uma tabela fixa de códigos de erro do MCU (`recovery.py`), o validador de pré-condições que recusa um plano malformado em vez de o passar adiante (`validation.py`) e a superfície JSON/HTTP simples do `http.server` da biblioteca padrão sobre a mesma lógica (`api.py`: `POST /decompose`, `POST /recover`, `GET /stats`) são reais e testados (59 testes, `pytest`), incluindo um teste de fuzzing que executa o `decompose_goal()` contra centenas de objetivos aleatórios/inválidos com uma semente fixa e afirma que nunca falha nem devolve um plano malformado. O que ainda NÃO é real: não há nenhum LLM local em todo este código - o `decompose.py` é correspondência de expressões regulares/modelos sobre um vocabulário pequeno e fixo de objetivos (montar/pick-and-place/inspecionar), não compreensão de linguagem, e nunca foi executado contra um módulo Hailo-10 real (este ambiente não tem nenhum). As funcionalidades "Fluxo de trabalho com agentes" e "Otimizado para Hailo-10" abaixo estão explicitamente marcadas `(planeado)` neste mesmo README - descrevem o substituto eventual do núcleo atual baseado em regras do `decompose_goal()`, não algo que exista hoje. Veja o `CHANGELOG.md` para saber exatamente o que foi entregue até agora e o ROTEIRO abaixo para o que continua em aberto.

**Limites conhecidos do planeador por regras:** um objetivo negado ou cancelado («não ...», «nunca ...»), que se ajuste a mais do que um modelo, sem objeto ou com mais de 512 carateres não produz plano. O objeto é lido das palavras que seguem o verbo, não do fim da frase. Uma decomposição é uma proposta, não uma ordem: `POST /decompose` responde `executable: false` com uma impressão digital, o custo estimado e uma explicação legível, e `POST /release` (ou `release_for_execution()`) recalcula o custo e a explicação a partir do plano e verifica a impressão digital da aprovação antes de se poder executar o que quer que seja. A aprovação ainda não está assinada: nomeia uma pessoa mas não é uma credencial. `FailureContext.attempt` faz com que as recuperações de `TIMEOUT` e `GRIP_LOST_SEAL` escalem para um operador após 1 e 3 tentativas automáticas.

---

> **Estado de segurança (safety e security):** este ecossistema não é um sistema de segurança certificado. Ainda não existe um caminho de E-STOP por hardware, nem limites ou interlocks impostos pelo firmware; os comandos de movimento só moveram máquinas reais numa impressora 3D e numa máquina pick and place (não numa CNC nem num laser), e nenhuma paragem aqui é uma função de segurança; as imagens de firmware são verificadas com CRC-32 e uma assinatura Ed25519, e uma compilação de versão recusa as chaves de desenvolvimento publicadas (os bootloaders do URTC atrás do relé já não usam uma chave partilhada: a placa principal verifica um registo Ed25519 contra uma tabela de chaves públicas, e uma placa de expansão só instala uma imagem quando a placa principal lhe confirmou essa imagem exata); TLS e TLS mútuo são opcionais e estão desativados por defeito; nenhuma placa própria foi ainda montada ou testada. Leia a [base de segurança](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md) e o [modelo de ameaças](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md) antes de confiar em qualquer afirmação aqui para a segurança de uma pessoa.

---

## 📋 Num relance

| | |
|---|---|
| Versão | `0.2.4` |
| Maturidade | Funcional |
| Testes | 581 (`python -m pytest -q tests`) |
| Tecnologia | Python / local LLM (Llama-3 class) |
| Destino | O Raspberry Pi CM5 de uma célula HYDRA-UMC |
| Em hardware real | Não aplicável: nada aqui corre em hardware |

**Ir para:** [Visão geral](#-visão-geral) · [Arquitetura](#-arquitetura) · [Segurança e proteção](#-segurança-e-proteção) · [Configuração](#-configuração) · [Início rápido](#-início-rápido) · [Testes](#-testes) · [Estrutura do repositório](#-estrutura-do-repositório) · [Projetos relacionados](#-projetos-relacionados)

## 🚦 Estado do projeto

Cada linha é uma parte deste repositório e a luz diz até onde chega hoje. É escrita com o que o repositório consegue demonstrar (testes, compilações, execuções), não com o que está previsto.

🟢 Feito e verificado · 🟡 Funciona, com limites conhecidos · 🟠 Feito a meio ou ainda por verificar · 🔴 Por fazer ou a não funcionar · ⚪ Não aplicável

| Área | Estado | O que significa aqui |
|---|---|---|
| Software | 🟡 | Funciona para o seu propósito principal; a verificação de honestidade deste README lista o que ainda falta |
| Testes | 🟢 | 581 testes automáticos, executados a cada alteração |
| Hardware real | ⚪ | Não aplicável: nada aqui corre em hardware |
| Interface e protocolos | 🟡 | As rotas ou mensagens que oferece estão documentadas e testadas com um cliente; ainda nem todos os clientes as usaram |
| Integração | 🟡 | Funciona em conjunto com os outros serviços na bancada de testes da CM5 e as suas mensagens seguem os contratos partilhados do SDK |
| Segurança | 🟡 | O controlo de acesso, os limites de entrada ou as assinaturas estão implementados e testados num computador; ninguém fora do projeto os reviu |
| Implantação | 🟡 | Instalado como serviço na bancada de testes da CM5 com o seu instalador e a sua unidade; reiniciado em cada atualização |
| Operação | 🟡 | Expõe /metrics no formato de texto do Prometheus com um resumo de saúde; ainda não está ligado a um painel de monitorização |
| Atualizações | 🟡 | Atualiza-se através do HYDRA-UMC-UPDATER (comboios assinados, cópias de segurança e reversão testados num computador) |
| Planeamento | 🟠 | O planeador funciona com cenas simuladas e objetivos de guião; nunca planeou para um robô real |
| Documentação | 🟢 | README em oito idiomas, verificado contra o manifesto a cada alteração |

## 🎯 Visão geral

O **HYDRA-UMC-SEMANTIC-PLANNER** é o "Orquestrador Lógico" do Nó de IA Cognitiva. Usa LLMs (grandes modelos de linguagem) locais para decompor objetivos complexos em primitivas robóticas executáveis.

Trata a ambiguidade de alto nível e fornece recuperação semântica de erros: se uma tarefa falha (por exemplo, "a pinça de vácuo perdeu a vedação"), o planeador raciocina sobre a causa e decide se aumenta a pressão, tenta de novo ou troca por uma ferramenta mecânica.

### Funcionalidades principais:
* 🧩 **Decomposição de tarefas (v0):** decomposição real, baseada em regras, de um vocabulário pequeno e conhecido de objetivos (por exemplo, "montar PCB") em comandos sequenciais para o robô. *(implementado como regras de modelo reais, ainda não um LLM - veja COMPILAR E EXECUTAR abaixo)*
* 🛡️ **Recuperação semântica (v0):** consulta real, baseada em regras, dos códigos de erro estruturados do MCU para uma ação de recuperação. *(implementada como uma tabela real e explícita sobre um vocabulário conhecido de códigos; os códigos desconhecidos escalam sempre para uma pessoa)*
* ✅ **Validação de pré-condições:** cada plano decomposto é verificado contra o que cada primitiva real realmente precisa antes de ser entregue - um plano que falhe é recusado, nunca passado em silêncio como pronto a executar. Um catálogo opcional e real de capacidades declaradas para o robô/célula de destino (`capabilities` em `validate_plan()`/`POST /decompose`) apanha também um passo bem formado para uma primitiva que esse robô nunca declarou suportar. *(implementado)*
* ✅ **Estado da pinça ao longo do plano:** o plano é percorrido com uma pinça simbólica (vazia no início): um GRIP quando já segura algo, e um RELEASE sem nada seguro ou de algo diferente do que se segura, são erros do plano no seu passo, encontrados antes de qualquer coisa se mover. Um plano pode terminar a segurar o seu alvo. Os parâmetros de um passo são só de leitura e com hash (`Params`), pelo que um plano não pode ser alterado depois de proposto. *(implementado)*
* 🌐 **API JSON/HTTP (v0.0.8):** o subcomando `serve` expõe exatamente a mesma lógica de `decompose`/`recover` num `http.server` simples da biblioteca padrão (`POST /decompose`, `POST /recover`, `GET /stats`) para chamadores que não sejam a própria CLI - só em loopback por omissão, de acordo com a unidade `systemd/hydra-umc-semantic-planner.service`. Veja [`docs/CLI_REFERENCE.md`](docs/CLI_REFERENCE.md) para cada comando, opção e código de saída reais, e [`docs/RECOVERY_CONTRACT.md`](docs/RECOVERY_CONTRACT.md) para o vocabulário público completo de códigos de erro.
* 🎲 **Determinístico + testado por propriedades:** o `decompose_goal()` está provado como determinístico (mesmo objetivo, mesmo plano, sempre) e testado por fuzzing contra centenas de objetivos aleatórios/inválidos - nunca falha, nunca devolve um plano malformado. *(implementado)*
* 🤖 **Fluxo de trabalho com agentes:** funciona como um agente local capaz de consultar o estado do sistema e as ferramentas. *(planeado)*
* ⚡ **Otimizado para Hailo-10:** aproveita 40 TOPS para raciocínio rápido em vários passos. *(planeado - precisa do LLM local real)*
* 👨‍👩‍👧 **Filho do Nó de IA Cognitiva:** funciona como um de quatro serviços irmãos
  sob o [HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)
  (a par do VLA-Engine, Voice-UI e Docs-QA), partilhando a imagem HydraOS e os pesos
  de modelos do pai em vez de manter cópias próprias.
* 📦 **Versionamento ao estilo conta-quilómetros:** A versão do `pyproject.toml` só é subida pelo comando `bump` explícito (`python tools/hydra_project_tool.py bump`, que executa o `bump_version.py`) - compilar nunca a altera.
* 🩺 **Um `GET /health` uniforme, fechado por predefinição:** `serve --health-open` (ou `HYDRA_UMC_SEMANTIC_PLANNER_HEALTH_OPEN=1`) faz o serviço responder a `GET /health` com `{"status": "ok", "service": ..., "version": ...}`, o mesmo corpo em todos os serviços da família; sem o interruptor a rota responde `404` como uma rota que não existe. Quem não estiver em loopback tem de apresentar o token bearer do serviço, e o corpo não contém caminhos, configuração nem segredos.
* 🪪 **A identidade do HYDRA-UMC-SERVER, desligada por predefinição:** `serve --identity-key-file FICHEIRO` (ou `HYDRA_UMC_SEMANTIC_PLANNER_IDENTITY_KEY_FILE=FICHEIRO`) faz o serviço aceitar o token assinado que o servidor emite no início de sessão, a par do seu próprio token: um visualizador pode ler mas não alterar, e um pedido sem credencial é recusado mesmo em loopback. Sem o interruptor nada muda.

## 🧩 Papel no HYDRA-UMC

O **HYDRA-UMC-SEMANTIC-PLANNER** transforma um objetivo de alto nível num plano feito de um vocabulário fechado de primitivas do robô e propõe uma recuperação quando um passo falha. Hoje baseia-se em regras, não num modelo de linguagem; um plano é apenas uma proposta até uma pessoa identificada aprovar esse plano exato.

> **Plataforma:** onde este README diz CM5, refere-se ao banco piloto que funciona hoje; a plataforma objetivo do HYDRA-UMC é uma NVIDIA Jetson Orin NX de 16 GB, um desenho que não foi construído nem testado.

## 🏛️ Arquitetura

<p align="center">
  <img src="images/architecture.svg" alt="HYDRA-UMC-SEMANTIC-PLANNER architecture" width="100%">
</p>

<details>
<summary>Versão em texto do diagrama (Mermaid)</summary>

```mermaid
flowchart TB
    GOAL["High-Level Goal"] --> LLM["Semantic LLM (Hailo-10)"]
    LLM --> SUB["Sub-task Generation"]
    SUB --> EXEC["Execution (Orchestrator)"]
    EXEC -- Failure --> FB["Error Context"]
    FB --> LLM
    LLM --> REC["Recovery Strategy"]
    REC --> EXEC
```

</details>

### ARQUITETURA E DECISÕES DE DESENHO

Este repositório é um **filho** da família do Nó de IA Cognitiva - o seu pai,
o [HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE),
detém a imagem HydraOS partilhada e os pesos de modelos quantizados, e liga este
serviço no `docker-compose.yml` a par dos seus três irmãos
(VLA-Engine, Voice-UI, Docs-QA):

* **Porque este filho não tem hardware/firmware/`os/`/`models/` próprios.**
  Corre inteiramente no CM5 + módulo M.2 Hailo-10 já pertencentes ao pai -
  manter os pesos dos modelos e a imagem HydraOS centralizados num só sítio evita quatro
  cópias divergentes, de vários gigabytes, em toda a família.
* **Porque uma estrutura `src/`.** Mantém o pacote instalável
  (`hydra_umc_semantic_planner`) separado das ferramentas da raiz do repositório
  (`bump_version.py`), de acordo com a estrutura usada por todos os outros projetos
  Python do ecossistema.
* **Porque o ponto de entrada começou por só imprimir a identidade/versão/papel.**
  A fase de andaimes (scaffolding) provou que o pacote instala, compila
  e importa limpo - na versão de Python de destino - antes de se acrescentar qualquer
  lógica real de planeamento/recuperação baseada em LLM, mantendo esse trabalho posterior
  isolado das questões de empacotamento. Entretanto o `main.py` ganhou
  subcomandos reais `decompose`/`recover`/`serve` (veja COMPILAR E EXECUTAR abaixo) - o
  `run.sh` simples, sem argumentos, continua a imprimir apenas a identidade/versão/papel,
  o que é intencional (uma verificação rápida de "o pacote instalou-se bem"), e não um sinal de que a
  própria CLI continue a ser um esboço.
* **Como isto se encaixa no resto do ecossistema.** Este planeador é o
  núcleo de decisão do Nó de IA Cognitiva: consome a intenção do seu irmão HYDRA-UMC-VOICE-UI
  e os tokens de ação do seu irmão HYDRA-UMC-VLA-ENGINE, e envia as decisões de
  missão resultantes a jusante para o HYDRA-UMC-ORCHESTRATOR para execução física.
* **Porque o `decompose.py` são modelos reais de expressões regulares e não um LLM local.** Um
  vocabulário pequeno e real de objetivos (montar/pick-and-place/inspecionar) é coberto por completo
  e com honestidade por regras hoje - o mesmo raciocínio do irmão HYDRA-UMC-DOCS-QA
  com o seu índice TF-IDF real em vez de um modelo de embeddings:
  um núcleo real e testável agora que um futuro planeador baseado em LLM pode
  substituir por detrás do mesmo contrato `decompose_goal()`.
* **Porque os códigos de erro do `recovery.py` correspondem ao contrato público de recuperação.**
  `INVALID_STATE`/
  `OUT_OF_RANGE`/`ESTOP_ACTIVE`/`TOOL_INCOMPATIBLE`/`TIMEOUT`/
  `UNSUPPORTED` são os erros estruturados reais que esse adaptador foi desenhado para
  devolver - a lógica de recuperação construída hoje contra esse vocabulário real
  continua válida quando o próprio adaptador existir, em vez de inventar uma
  taxonomia de erros paralela que teria de ser reconciliada mais tarde.
* **Porque `ESTOP_ACTIVE`/`UNSUPPORTED`/códigos desconhecidos escalam sempre para uma
  pessoa.** Respeita a regra de segurança de todo o ecossistema de que as camadas de IA, interface e
  nuvem nunca anulam uma condição de segurança física - este planeador
  propõe uma ação de recuperação, nunca limpa um E-STOP nem adivinha um
  erro que não reconhece.
* **Porque o `validation.py` existe mesmo que os modelos reais do `decompose.py` nunca produzam
  na prática um plano inválido.** Um modelo fixo pode garantir parâmetros bem
  formados por construção - um futuro planeador baseado em LLM não pode. O `validate_plan()`
  é o contrato real e explícito que esse planeador teria de satisfazer, verificado aqui
  e agora contra o único planeador que existe hoje, para que o próprio contrato
  fique provado correto antes de algo mais difícil ter de o cumprir. O seu argumento opcional `capabilities`
  é deliberadamente a metade limitada de "este plano é realmente
  executável" que se pode responder *antes* da execução - a verificação real de
  PÓS-condições (a `GRIP` acabou mesmo a segurar o seu alvo) precisa de
  retorno em direto de um executor real (HYDRA-UMC-ORCHESTRATOR) que este
  projeto ainda não tem, pelo que não é tentada aqui.
* **Porque o `decompose_goal()` é testado por fuzzing com uma semente aleatória fixa
  em vez do `hypothesis`.** Este projeto (como o resto do
  ecossistema) fica só com a biblioteca padrão - um ciclo reproduzível, com semente, de `random.Random`
  sobre centenas de objetivos sintéticos obtém a mesma propriedade real
  (nunca falha, nunca devolve um plano malformado) sem uma nova
  dependência.

**Um plano como Operation.** `POST /decompose` responde também com `operation`: a proposta expressa como a Operation comum do SDK (`kind` `execute_plan`, `status` `received`, o `target` e a `priority` do pedido, os passos, o objetivo e a impressão digital em `params`; o mesmo plano é o mesmo `operation_id`). É a forma que o orquestrador e o despachante de trabalhos aceitam como missão ou como trabalho. Não liberta nada: `executable` continua `false` até `POST /release`.

## 🖼️ Capturas de ecrã

Capturadas numa bancada de testes com dados de exemplo inventados e sem qualquer instalação real por trás.

<p align="center">
  <img src="images/screenshots/decompose.png" alt="Plano e recuperação" width="100%">
</p>

<p align="center"><em>Um objetivo dividido em passos e o que fazer quando um passo excede o prazo.</em></p>

## 🔒 Segurança e proteção

As aprovações são assinadas por predefinição: `serve` precisa de `plan_approval.key_file` e `plan_approval.robot_id` (ou de `--approval-key-file FICHEIRO --robot-id ROBOT`) e faz com que `POST /release` exija `robot_id`, `issued_at_ms`, `expires_at_ms` e uma `signature` HMAC-SHA256 (ou Ed25519, com `plan_approval.algorithm` definido como `Ed25519`) sobre a impressão digital do plano, o aprovador, o robô e uma janela de tempo de uma hora no máximo, pelo que uma aprovação sem assinatura, alterada, expirada ou de outro robô não liberta nada; `sign-approval` produz os campos. A chave (pelo menos 16 bytes) fica num ficheiro da instalação, nunca no repositório; `plan_approval.require_signed` em `false` é um interruptor apenas para desenvolvimento. A aprovação é também dada por uma pessoa com sessão iniciada: com a identidade do HYDRA-UMC-SERVER (`--identity-key-file`), `POST /release` exige o token assinado de um operador ou administrador e `approved_by` tem de ser essa pessoa; sem a chave, toda a libertação é recusada com o motivo. `plan_approval.require_identity` em `false` relaxa isto (uma bancada sem o SERVER). Um administrador pode alterá-lo com o planeador em execução (`GET`/`POST /settings`, com confirmação para o relaxar) e o STUDIO mostra o interruptor.

## ⚙️ Configuração

Simulação de planos (desligada por predefinição): com `plan_simulation.enabled` a `true` no ficheiro de configuração, `POST /plan/simulate` verifica uma lista de passos contra restrições declaradas (caixa do espaço de trabalho, catálogo de localizações, robôs disponíveis, tempo máximo por passo e por plano, recursos que só um passo pode ter de cada vez, ordem das dependências, a garra de cada robô) e percorre-a com um relógio simulado. Responde com um veredicto que lista TODAS as regras violadas com o seu passo, valor e limite e, quando se deduz, uma sugestão determinista; nunca executa nem liberta nada, e uma entrada que não entende dá um 400, nunca um «aceite». Com o interruptor desligado, a rota responde 404 como antes. Veja `docs/PLAN_SIMULATION.md`.

Porta de segurança antes de libertar (desligada por predefinição): com `safety_gate.enabled` a `true`, `POST /release` consulta também o HYDRA-UMC-SAFETY-ZONES sobre o seu último veredicto (`GET /state`) e não liberta nada a não ser que seja READY, recente (`max_age_ms`) e, por predefinição, assinado (`require_signature`, `algorithm`, `key_file`). Falha fechada: um serviço de segurança que não responde, uma resposta que não é um veredicto, um veredicto antigo, sem assinatura, falsificado ou repetido e qualquer estado diferente de READY impedem a libertação do plano, com o motivo; a aprovação da pessoa continua a ser necessária. Intents de voz (desligado por predefinição): com `voice_intents.enabled` a `true`, `POST /voice/intent` recebe um intent já interpretado pelo HYDRA-UMC-VOICE-UI e, para `start_mission`, procura a missão em `voice_intents.mission_goals`; o objetivo segue então o caminho de `POST /decompose` e a resposta é uma proposta que ainda precisa de `POST /release`. `stop` e `status` nunca se tornam planos. Com os interruptores desligados ambos comportam-se como antes. Todos os valores vivem em `configs/semantic-planner.json`.

Planeamento simbólico (desligado por predefinição): com `symbolic_planner.enabled` a `true`, o objetivo que as regras entenderam passa a ser um pequeno problema PDDL-lite (pré-condições, pré-condições negadas, efeitos de adição e remoção) e `decompose_goal()` obtém os passos de uma pesquisa em largura determinista limitada por `max_nodes` e `max_plan_length`; o plano é reproduzido a partir do estado inicial e descartado se alguma pré-condição se quebrar. Apenas propõe: a validação, a impressão digital e a aprovação da pessoa em `POST /release` não mudam, e se não encontrar nada a resposta é uma falha de correspondência, nunca o modelo. Memória das recuperações (desligada por predefinição): com `failure_memory.enabled` a `true`, `POST /recover/outcome` regista como terminou uma recuperação proposta (componente, código de erro, ação, SUCCESS ou FAILURE, e mais nada: nunca o texto livre de uma falha) numa memória limitada por `max_entries` e `ttl_s`; uma ação que falhou `min_failures` vezes sem nunca resultar passa a `ESCALATE_TO_OPERATOR`. A memória só pode tornar uma recuperação mais cautelosa. Todos os valores estão em `configs/semantic-planner.json`.

Perfil de implementação face a desenvolvimento (porta de segurança): o ficheiro geral `configs/semantic-planner.json` mantém `safety_gate.enabled` a `false`, pelo que um planeador iniciado à mão para desenvolver comporta-se como sempre. O perfil `configs/deploy-cm5.json`, que a unidade systemd escolhe através de `HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`, ATIVA a porta: um plano só é libertado enquanto o HYDRA-UMC-SAFETY-ZONES responder com um veredicto fresco, READY e com assinatura válida, e a chave de verificação é lida de um ficheiro fora do repositório (`/etc/hydra-umc/safety-state.key`, nunca impressa). Com `safety_gate.start_without_key` a `true` (como faz o perfil), um ficheiro de chave em falta ou inutilizável não impede o arranque do planeador: `/decompose` e as propostas continuam a funcionar e `POST /release` recusa com o motivo. Exportação da memória (desligada por predefinição): com `failure_memory.export.enabled` a `true`, cada resultado registado é enviado para um HYDRA-UMC-DATALAKE local (`POST /ingest/batch`, tipo `recovery_outcome`, campo `componente/código_de_erro/ação`, valor 1 ou 0; mais nada sai da máquina) por um fio próprio com fila limitada e novas tentativas limitadas; ao arrancar, a memória volta a ler as falhas que o data lake ainda guarda (`load_on_start`), validando cada registo e ignorando os corrompidos, de modo que um recarregamento só pode tornar uma recuperação mais cautelosa. Um data lake que não esteja nesta máquina exige `token_file` e https, ou `allow_plaintext` indicado de propósito.

Documentação de um código de erro (desligada por predefinição): com `docs_qa.enabled` a `true`, `POST /recover` responde também com um bloco `documentation` com o que o HYDRA-UMC-DOCS-QA diz do código de erro (`GET /error?code=`), com a sua citação. É um conselho para quem lê a proposta: a ação e o motivo nunca dependem dele, e se o DOCS-QA estiver em baixo, lento ou não conhecer o código o bloco diz `unavailable` ou `not_found`. Só se contacta o endereço configurado (loopback, salvo se `docs_qa.allow_remote` for `true`, sem credenciais no endereço, sem seguir redirecionamentos), a resposta tem tamanho limitado e é limpa de caracteres de controlo, e o token é lido de `docs_qa.token_file`.

## 🚀 Início rápido

Requer Python 3.10 ou superior.

```bash
./build.sh  # Linux, macOS (build.bat on Windows)
./run.sh decompose "assemble the pcb"
./run.sh recover --component gripper --error-code TIMEOUT
./run.sh serve --port 8110
```

## 🧪 Testes

581 testes automáticos correm com `python -m pytest -q tests`. Não precisam de hardware nem de nada fora desta máquina.

A CI executa `HYDRA_UMC_CI=1 python tools/ci_validate.py`, que verifica o manifesto, os documentos, os oito README e as imagens.

## 🏗️ Compilação e publicação

Requer o Python >= 3.10.

```bash
# Linux / macOS / Git Bash
./build.sh   # cria o .venv, instala o pacote (editável), verifica a importação
./run.sh     # executa o ponto de entrada

# Windows (cmd)
build.bat
run.bat
```

`build.sh`/`build.bat` nunca altera a versão (só `python tools/hydra_project_tool.py bump` a sobe) e executa a suite de testes real
(`pytest tests/`). Saída esperada de um `run.sh` simples:

```text
HYDRA-UMC-SEMANTIC-PLANNER v0.2.4
Semantic Planner (Hailo-10) - decomposes high-level goals into robotic primitives and recovers from execution failures.
```

Os subcomandos reais decompõem um objetivo ou propõem uma recuperação:

```bash
./run.sh decompose "assemble the pcb"
./run.sh recover --component gripper --error-code GRIP_LOST_SEAL --detail "vacuum gripper lost seal"

# Windows
run.bat decompose "assemble the pcb"
run.bat recover --component gripper --error-code GRIP_LOST_SEAL --detail "vacuum gripper lost seal"
```

Cada plano real decomposto é verificado contra as pré-condições reais do
`validation.py` antes de ser impresso. Os modelos do `decompose.py` passam
sempre; um plano que falhasse seria antes recusado:

```text
Plan for: "broken" FAILED precondition validation:
  step 1 (GRIP): missing required param 'target'
```

A mesma lógica de `decompose`/`recover` está também acessível por HTTP, para
chamadores que não sejam a própria CLI:

```bash
./run.sh serve --addr 127.0.0.1 --port 8109
# noutro terminal:
curl -s -X POST http://127.0.0.1:8109/decompose -d '{"goal": "assemble the pcb"}'
```

Veja o [`docs/CLI_REFERENCE.md`](docs/CLI_REFERENCE.md) para a referência completa de comandos/opções/códigos de saída e o [`docs/RECOVERY_CONTRACT.md`](docs/RECOVERY_CONTRACT.md) para o vocabulário público de códigos de erro de recuperação.

### 🩺 Resolução de problemas

* **`python: command not found` / a compilação falha no passo 1.** Requer o
  Python >= 3.10 no `PATH`. No Windows, instale a partir de
  [python.org](https://python.org) e confirme que "Add to PATH" ficou
  marcado durante a instalação; `python3` é o nome habitual no Linux/macOS.
* **O `build.sh` falha ao ativar o venv.** O `python3 -m venv .venv`
  dispõe o script de ativação de forma diferente por plataforma:
  `.venv/bin/activate` no Linux/macOS, `.venv/Scripts/activate` no
  Windows (também verdade para um venv de Python do Windows usado a partir do Git Bash).
  O `build.sh` já verifica ambos os caminhos - se ainda assim falhar, apague o
  `.venv/` e volte a executar `./build.sh` para o reconstruir de raiz.
* **O `pip install -e .` falha.** Normalmente um `.venv/` obsoleto. Apague a
  pasta `.venv/` e volte a executar `./build.sh`/`build.bat` para a recriar.
* **O `import OK` nunca aparece.** Significa que o próprio `python -c "import
  hydra_umc_semantic_planner"` falhou - volte a executar com o venv
  ativo para ver o traceback real.

## 📂 Estrutura do repositório

<p align="center">
  <img src="images/repository-structure.svg" alt="Repository structure of HYDRA-UMC-SEMANTIC-PLANNER" width="100%">
</p>

<details>
<summary>Versão em texto da árvore</summary>

```text
HYDRA-UMC-SEMANTIC-PLANNER/
├── src/hydra_umc_semantic_planner/   código-fonte
│   ├── __init__.py                   Descrição e versão do pacote
│   ├── primitives.py                 Vocabulário fechado e real de primitivas de comandos do robô
│   ├── decompose.py                  Decomposição real de tarefas baseada em regras
│   ├── recovery.py                   Recuperação semântica real de erros baseada em regras
│   ├── validation.py                 Validação real de pré-condições sobre um Plan decomposto
│   ├── api.py                        Superfície JSON/HTTP simples (http.server da biblioteca padrão) sobre decompose/recover
│   ├── main.py                       Ponto de entrada + subcomandos reais `decompose`/`recover`
│   └── approval.py                   O que tem de ser verdade antes de um plano chegar a uma camada que executa
├── tests/                            Testes reais: decomposição, recuperação, validação, api, testes de propriedades, CLI de ponta a ponta
├── docs/                             Documentação e base de conhecimento
├── images/                           Banner e capturas do README
├── configs/                          configuração da política de recuperação
├── systemd/                          unidade de serviço
├── tools/                            ferramentas do projeto e verificações da CI
├── .github/                          fluxo de CI e modelos de problemas
├── pyproject.toml                    Metadados do pacote (versão subida só pelo comando bump explícito)
├── bump_version.py                   Incremento de versão tipo conta-quilómetros (só é executado pelo comando `bump` explícito)
├── bump_manifest_version.py          Sincroniza a versão do hydra-umc.project.json com a nativa (--sync)
├── build.sh / build.bat              Cria o venv, instala (com extras de desenvolvimento), executa os testes, verifica a importação
├── run.sh / run.bat                  Executa o ponto de entrada (reencaminha argumentos, por exemplo `decompose`)
├── CHANGELOG.md                      o que mudou em cada versão
├── Dockerfile                        imagem de contentor
├── build-test.sh                     verificação de compilação sem alterações
├── hydra-umc.project.json            manifesto: versão, maturidade, família
└── test.sh                           executa os testes
```

</details>

## 🗺️ Roteiro e limites conhecidos

**Limites conhecidos hoje**

* **Fase 1:** implementação do motor VLA e processamento de entrada multimodal no Hailo-10.
* **Fase 2:** integração do planeador semântico com modelos comportamentais do enxame e memória de longo prazo.
* **Fase 3:** execução local de baixa latência da Voice UI e cancelamento de ruído industrial.
* **Fase 4:** coordenação multiagente para a decomposição partilhada de objetivos e a otimização da recuperação semântica.

## 🌍 Idiomas

Este README e os documentos do repositório existem em oito idiomas: inglês, espanhol, alemão, francês, italiano, japonês, chinês e português (Portugal). São escritos em conjunto e a CI verifica que os oito ficheiros têm as mesmas secções e as mesmas ligações. Este repositório não tem ecrã nem catálogo de mensagens próprios, por isso não há textos de interface para traduzir.

## 🔗 Projetos relacionados

Este projeto faz parte do ecossistema de robótica HYDRA-UMC do mesmo autor (JuanenRac / Electro Hobby 3D). Vale a pena conhecê-los, porque um pedido pode ser, na verdade, sobre um destes e não sobre este repositório.

**Projeto-mãe**
- **[HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)** — centro de integração do pipeline cognitivo do Hailo-10 (orquestração de LLM/VLA/voz); o pai de que este repositório é uma etapa ou consumidor específico, dentro do seu próprio pipeline cognitivo.

**Projetos irmãos** — as outras etapas/consumidores do próprio pipeline cognitivo Hailo-10 do HYDRA-UMC-COGNITIVE-NODE
- **[HYDRA-UMC-VOICE-UI](https://github.com/JuanenRac/HYDRA-UMC-VOICE-UI)** — front-end de voz real (VAD + analisador de intenções) com um relé para o relógio limitado e protegido por confirmação.
- **[HYDRA-UMC-VLA-ENGINE](https://github.com/JuanenRac/HYDRA-UMC-VLA-ENGINE)** — codificação/descodificação real de tokens de ação e geração de trajetórias para um modelo Visão-Linguagem-Ação.
- **[HYDRA-UMC-DOCS-QA](https://github.com/JuanenRac/HYDRA-UMC-DOCS-QA)** — pesquisa real de documentos TF-IDF só com a biblioteca padrão sobre a documentação Markdown deste ecossistema.
- **[HYDRA-UMC-LOCAL-TECHNICIAN](https://github.com/JuanenRac/HYDRA-UMC-LOCAL-TECHNICIAN)** — técnico de manutenção de IA local, protegido por políticas, para o próprio ecossistema: observa, diagnostica e propõe correções; os dois níveis de maior risco não estão implementados de propósito.

**Diretamente relacionados**
- **[HYDRA-UMC-ORCHESTRATOR](https://github.com/JuanenRac/HYDRA-UMC-ORCHESTRATOR)** — centro de integração com um contrato real de relatório de saúde gRPC/Protobuf e uma máquina de estados de missões; recebe as decisões de missão deste planeador.

**Também fazem parte do ecossistema**

*Hardware e plataforma centrais*
- **[HYDRA-UMC](https://github.com/JuanenRac/HYDRA-UMC)** — o desenho da placa-mãe do braço robótico: anfitrião NVIDIA Jetson Orin NX + STM32H757 de dois núcleos (a CM5 fica como banco piloto), pensado para orquestrar até 8 braços de ferramenta por CAN-OTA/SPI-OTA (firmware numa fase inicial; ainda sem placa montada).
- **[HYDRA-UMC-OS](https://github.com/JuanenRac/HYDRA-UMC-OS)** — camada de produto reproduzível do Raspberry Pi OS para o CM5: agente só de leitura, configuração/perfis validados, aprovisionamento Wi-Fi de primeiro contacto.
- **[HYDRA-UMC-SDK](https://github.com/JuanenRac/HYDRA-UMC-SDK)** — o contrato JSON-Schema partilhado e a fronteira de software de controlo de trabalhos contra a qual cada bridge valida os seus comandos (não é uma função de segurança certificada).
- **[HYDRA-UMC-CONNECTOR-HUB](https://github.com/JuanenRac/HYDRA-UMC-CONNECTOR-HUB)** — registo declarativo de manifestos de adaptador e validador para conectores de máquinas externas; estende a ideia de contrato do SDK a máquinas externas sem substituir os projetos de gateway industrial.

*Backend central e clientes*
- **[HYDRA-UMC-SERVER](https://github.com/JuanenRac/HYDRA-UMC-SERVER)** — o back-end headless real (REST/WebSocket) com que todos os clientes de controlo realmente comunicam.
- **[HYDRA-UMC-STUDIO](https://github.com/JuanenRac/HYDRA-UMC-STUDIO)** — painel web de controlo com visualização 3D em tempo real de vários robôs.
- **[HYDRA-UMC-SUITE](https://github.com/JuanenRac/HYDRA-UMC-SUITE)** — centro de comando de enxame para desktop (PySide6) para vários servidores ao mesmo tempo, empacotado como executável independente.
- **[HYDRA-UMC-ANDROID-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-ANDROID-CONTROL)** — aplicação Android nativa de controlo, com início de sessão biométrico e um companheiro Wear OS emparelhado.
- **[HYDRA-UMC-IOS-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-IOS-CONTROL)** — aplicação de controlo para iOS/iPadOS (SwiftUI) com sincronização WebSocket em tempo real.
- **[HYDRA-UMC-DSI](https://github.com/JuanenRac/HYDRA-UMC-DSI)** — interface tátil nativa para o ecrã tátil DSI de 7" integrado, executada no próprio CM5.
- **[HYDRA-UMC-EDITOR-URDF](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-URDF)** — criador/editor gráfico de URDF para desktop que envia os modelos concluídos para o catálogo do STUDIO.
- **[HYDRA-UMC-EDITOR-STL](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-STL)** — editor de modelos STL para desktop que transforma/substitui/remove/adiciona peças reais no mesmo catálogo de modelos que o HYDRA-UMC-EDITOR-URDF também edita.
- **[HYDRA-UMC-BRIDGE-AMR](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-AMR)** — fronteira de coordenação para frotas AGV/AMR através de um publicador MQTT VDA 5050 (testado apenas contra uma frota emulada).
- **[HYDRA-UMC-BRIDGE-CNC](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-CNC)** — coordenador de células CNC de alto nível com acesso ao estado GRBL e aos bytes de controlo (testado apenas contra um emulador).
- **[HYDRA-UMC-BRIDGE-DROIDS](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-DROIDS)** — fronteira de coordenação para droides com patas/humanoides, com um emissor de comandos para o Boston Dynamics Spot (testado apenas contra um emulador).
- **[HYDRA-UMC-BRIDGE-LASER](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-LASER)** — coordenador de células laser que lê 3 sinais GPIO (chave, caixa e interlock) (testado apenas contra um chip simulado; não pode armar nem disparar um laser).
- **[HYDRA-UMC-BRIDGE-OPENPNP](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-OPENPNP)** — coordenador seguro de fluxo de placa de alto nível para pick-and-place com OpenPnP.
- **[HYDRA-UMC-BRIDGE-PRINTER3D](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-PRINTER3D)** — fronteira de coordenação segura para impressoras 3D Moonraker/Klipper, com comandos de trabalho reais protegidos por portas.
- **[HYDRA-UMC-BRIDGE-ROS2](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-ROS2)** — coordenador com um transporte ROS 2 baseado em rclpy importado sob demanda (ainda não executado contra uma instalação ROS 2).
- **[HYDRA-UMC-BRIDGE-UAV](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-UAV)** — fronteira de coordenação para UAV com câmara, com um emissor de comandos MAVLink (testado apenas contra um emulador).

*Plataforma de ferramentas URTC*
- **[URTC](https://github.com/JuanenRac/URTC)** — firmware da placa física Universal Robot Tool Controller, mais de 25 perfis de ferramenta por barramento CAN.
- **[URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER)** — ferramenta gráfica de gravação para desktop das placas URTC, por CAN-OTA e também SWD/JTAG de chip completo.
- **[URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER)** — ferramenta de diagnóstico CAN em tempo real para desktop das placas URTC, com um painel por perfil de ferramenta.
- **[URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO)** — alternativa no navegador ao URTC-TESTER através da Web Serial API, sem instalação local.
- **[URTC-GATEWAY](https://github.com/JuanenRac/URTC-GATEWAY)** — gateway à frente do barramento CAN do URTC: lista de identificadores permitidos, limite de taxa e chave de sessão; software testado num computador, ainda não num barramento real.

*Nó de IA de visão (Hailo-8)*
- **[HYDRA-UMC-VISION-NODE](https://github.com/JuanenRac/HYDRA-UMC-VISION-NODE)** — centro de integração do pipeline de visão Hailo-8, com uma verificação real de prontidão de hardware por fase.
- **[HYDRA-UMC-DETECTION-HEF](https://github.com/JuanenRac/HYDRA-UMC-DETECTION-HEF)** — registo real de modelos compilados com verificação segura de carga por arquitetura Hailo e soma de verificação.
- **[HYDRA-UMC-VISION-STREAMER](https://github.com/JuanenRac/HYDRA-UMC-VISION-STREAMER)** — pipeline GStreamer real e gerador de configuração MediaMTX com uma fronteira de integração HailoRT real.
- **[HYDRA-UMC-VISUAL-SERVOING-API](https://github.com/JuanenRac/HYDRA-UMC-VISUAL-SERVOING-API)** — lei de correção de servovisão baseada em posição com autorização condicionada ao estado da zona; ainda sem estimativa de pose por câmara.
- **[HYDRA-UMC-SAFETY-ZONES](https://github.com/JuanenRac/HYDRA-UMC-SAFETY-ZONES)** — lógica v0 de violação de zonas, atualidade da calibração e pedido de E-STOP que lê as posições dos objetos de um ficheiro; nenhum detetor a alimenta e ainda não há E-STOP físico ligado.

*Orquestração e enxame*
- **[HYDRA-UMC-JOB-DISPATCHER](https://github.com/JuanenRac/HYDRA-UMC-JOB-DISPATCHER)** — fila real de trabalhos por prioridade com deduplicação, sobre uma API HTTP real.
- **[HYDRA-UMC-NODE-HEALING](https://github.com/JuanenRac/HYDRA-UMC-NODE-HEALING)** — vigilante real de saúde da frota por gRPC com repetição/recuo e deteção de identidade incoerente.
- **[HYDRA-UMC-PATH-PLANNER-3D](https://github.com/JuanenRac/HYDRA-UMC-PATH-PLANNER-3D)** — planeador real de trajetórias 3D baseado em RRT com validação real de colisões com obstáculos e espaço de trabalho.
- **[HYDRA-UMC-SWARM-SYNC](https://github.com/JuanenRac/HYDRA-UMC-SWARM-SYNC)** — sincronização real de estado CRDT LWW-Element-Map, testada por propriedades para a convergência de várias células.

*Gémeo digital e simulação*
- **[HYDRA-UMC-TWIN](https://github.com/JuanenRac/HYDRA-UMC-TWIN)** — centro de integração do motor de gémeo digital, com um contrato real de sincronização de compatibilidade de versões.
- **[HYDRA-UMC-HIL-BRIDGE](https://github.com/JuanenRac/HYDRA-UMC-HIL-BRIDGE)** — encaminhador hardware-in-the-loop com um interlock de software de colisão entre a simulação e o hardware real (testado sem hardware real).
- **[HYDRA-UMC-PHYSICS-REPLICA](https://github.com/JuanenRac/HYDRA-UMC-PHYSICS-REPLICA)** — cinemática direta real e validação de limites de juntas sobre um subconjunto real de URDF.
- **[HYDRA-UMC-SYNTHETIC-DATA-GEN](https://github.com/JuanenRac/HYDRA-UMC-SYNTHETIC-DATA-GEN)** — gerador procedural real de cenas 2D com exportação de anotações YOLO/COCO.

*Dados e análise*
- **[HYDRA-UMC-DATALAKE](https://github.com/JuanenRac/HYDRA-UMC-DATALAKE)** — armazém real de séries temporais sobre sqlite3 com uma API HTTP real de ingestão/consulta.
- **[HYDRA-UMC-ANOMALY-DETECTOR](https://github.com/JuanenRac/HYDRA-UMC-ANOMALY-DETECTOR)** — detetor real de anomalias por FFT e linha de base estatística, com monitorização de deriva.
- **[HYDRA-UMC-PRODUCTION-REPORTS](https://github.com/JuanenRac/HYDRA-UMC-PRODUCTION-REPORTS)** — cálculo real de OEE/disponibilidade sobre o histórico do DATALAKE, com exportação CSV reprodutível.
- **[HYDRA-UMC-TELEMETRY-COLLECTOR](https://github.com/JuanenRac/HYDRA-UMC-TELEMETRY-COLLECTOR)** — pipeline real de ingestão CAN/WebSocket para o DATALAKE, com deduplicação por sequência.

*Gateway industrial*
- **[HYDRA-UMC-GATEWAY-INDUSTRIAL](https://github.com/JuanenRac/HYDRA-UMC-GATEWAY-INDUSTRIAL)** — centro de integração que retransmite para protocolos industriais, com uma camada real de lista de comandos permitidos e contrapressão.
- **[HYDRA-UMC-OPCUA-SERVER](https://github.com/JuanenRac/HYDRA-UMC-OPCUA-SERVER)** — espaço de endereços OPC-UA real, verificado com uma sessão de cliente real do protocolo binário.
- **[HYDRA-UMC-MQTT-BROKER](https://github.com/JuanenRac/HYDRA-UMC-MQTT-BROKER)** — broker MQTT real com autenticação opcional por cliente e ACL de tópicos.
- **[HYDRA-UMC-MTCONNECT-ADAPTER](https://github.com/JuanenRac/HYDRA-UMC-MTCONNECT-ADAPTER)** — endpoints XML MTConnect `/probe` e `/current` reais com saída em modo degradado.

*Ferramentas complementares e operações do ecossistema*
- **[HYDRA-UMC-DASHBOARD-AI](https://github.com/JuanenRac/HYDRA-UMC-DASHBOARD-AI)** — painéis de Resumos Inteligentes e Realce de Anomalias sobre o DATALAKE/ANOMALY-DETECTOR, com um recurso estatístico honesto.
- **[HYDRA-UMC-TOOL-CLI](https://github.com/JuanenRac/HYDRA-UMC-TOOL-CLI)** — CLI da frota com um contrato de códigos de saída real e estável, um cliente vivo genuíno da API do HYDRA-UMC-SERVER.
- **[HYDRA-UMC-WATCH](https://github.com/JuanenRac/HYDRA-UMC-WATCH)** — aplicação companheira WearOS com padrões de alerta tátil e um relé de voz para o telemóvel emparelhado (ainda não executada num relógio físico).
- **[URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK)** — firmware de um rack de montagem de placas com descodificação real do ID da ferramenta e lógica de pré-aquecimento Smart Idle.
- **[URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL)** — firmware mais um companheiro de visão em Python real para uma cabeça de ferramenta de inspeção térmica/RGB.
- **[HYDRA-UMC-UPDATER](https://github.com/JuanenRac/HYDRA-UMC-UPDATER)** — ferramenta administrativa de desktop que descobre, clona e atualiza todos os repositórios deste ecossistema.
- **[HYDRA-UMC-OS-REBUILDER](https://github.com/JuanenRac/HYDRA-UMC-OS-REBUILDER)** — ferramenta de desktop para Windows/Linux que constrói uma imagem do CM5 pronta a gravar com as versões mais recentes do ecossistema, com configuração de primeiro arranque de Wi-Fi/utilizador/SSH ao estilo do Raspberry Pi Imager.
- **[HYDRA-UMC-OPS-AGENT](https://github.com/JuanenRac/HYDRA-UMC-OPS-AGENT)** — coordenador de incidentes de manutenção: um papel de borda de poucos privilégios recolhe um inventário/estado higienizado, um papel de plano de controlo mostra-o só de leitura e pede a um fornecedor de IA que sugira um diagnóstico; nunca aplica um patch nem implanta nada.
- **[HYDRA-UMC-DEV-SERVER](https://github.com/JuanenRac/HYDRA-UMC-DEV-SERVER)** — anfitrião de desenvolvimento reproduzível (Raspberry Pi 5 / CM5) que guarda o código-fonte do ecossistema e executa tarefas limitadas de compilação/teste numa fila durável; um papel de desenvolvimento dedicado, explicitamente não um CM5 operacional.

## 📚 Documentação

Onde ler mais:

* [Base de segurança do ecossistema](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md)
* [Modelo de ameaças do ecossistema](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md)
* [Registo de alterações deste repositório](CHANGELOG.md)
* [Licença deste repositório](LICENSE.md)

## 🤝 Contribuir e comunidade

* Antes de um pull request execute `HYDRA_UMC_CI=1 py -3 tools/ci_validate.py` (ou `HYDRA_UMC_CI=1 python3 tools/ci_validate.py`): tem de imprimir `CI_VALIDATION=PASS`. Não execute `build.sh` nem `build.bat` para esta verificação; compilar não é verificar.
* Os oito README são escritos a partir de uma única fonte em HYDRA-UMC-DOCS; não os edite à mão. Altere a fonte e escreva-os de novo com `tools/make_readmes.py`.
* Não afirme num README o que não foi executado: diga «simulado» ou «não testado em hardware» quando for a verdade.
* Consulte [CONTRIBUTING.md](CONTRIBUTING.md), o [código de conduta](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md) e [SUPPORT.md](SUPPORT.md).

## 👤 AUTOR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LICENÇA

GPL-3.0-or-later - [LICENSE](LICENSE).
