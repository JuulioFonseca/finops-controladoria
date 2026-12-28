# Hub de Automação em Controladoria, Tesouraria & MIS — Case Study

**Um hub web em produção que unificou 9 frentes operacionais de controladoria, tesouraria e MIS multiempresa** — ERP, Banco Central, multi-blockchain, fila automática e ETL gerencial em um único painel. São **48 módulos Python (~19 mil linhas)** e **~10 mil linhas de JavaScript**, construídos para eliminar gargalos reais de fechamento: lançamentos que levavam **~3 minutos por item** passaram a ser processados em lote a **~100 itens/minuto**, e a tesouraria cripto de dezenas de carteiras, antes conferida uma a uma, virou posição consolidada com paridade oficial do Banco Central.

> **Aviso de confidencialidade:** Este repositório é um **estudo de caso de arquitetura e engenharia**. Todo o código proprietário, credenciais, nomes de entidades, endereços de carteiras, saldos reais e regras internas de negócio foram omitidos. Os trechos em `snippets/` representam apenas padrões genéricos de engenharia extraídos e sanitizados, e todos os dados exibidos na página demonstrativa são **100% fictícios**.

**[Página demonstrativa interativa](https://juuliofonseca.github.io/finops-controladoria/)** — simuladores de Tesouraria Cripto + PTAX, Processamento OFX em lote, Watcher de Fila e Arquitetura clicável, com dados fictícios.

---

## 1. O Problema Resolvido

Em rotinas de **Controladoria, Tesouraria e MIS multiempresa**, o fechamento costuma sofrer com quatro gargalos recorrentes:

1. **Fragmentação operacional:** extração de relatórios, envios em lote, alterações cadastrais e consultas de câmbio espalhados em logins diferentes de ERP, planilhas locais e exploradores externos.
2. **Tesouraria cripto manual:** consulta carteira a carteira em redes distintas (TRON, Bitcoin, Ethereum), conversão manual para reais via PTAX e conciliação tardia com o ERP.
3. **Lançamentos e OFX item a item:** horas gastas conferindo duplicidades e classificando registros manualmente (~3 min/item) antes do fechamento.
4. **Risco operacional em automações caseiras:** scripts sem controle de concorrência, arquivos corrompidos durante sincronização em nuvem, arredondamentos incorretos com `float` e exposição indevida em rede local.

---

## 2. Visão Geral da Arquitetura

A solução unificou **9 frentes operacionais** em um único **Hub Web local/intranet** (Flask + Waitress + APIs REST + Orquestrador + Watcher), atendendo um grupo multiempresa com governança de exceções.

```mermaid
flowchart LR
    subgraph Fontes["Fontes Externas & Entradas"]
        ERP["ERP Multiempresa\n(APIs REST)"]
        BCB["Banco Central\n(PTAX · SGS · Focus)"]
        CHAIN["Blockchains\n(TRON · BTC · ETH)"]
        DRIVE["Pasta de Fila\n(Sync Drive / OFX / JSON)"]
    end

    subgraph Core["Hub de Automação (Python · Flask · Waitress)"]
        SEC["Camada de Segurança\nX-API-Key · Anti-CSRF · Rate Limit"]
        ORQ["Orquestrador & Watcher\nAgendamento · Paralelismo · Quarentena"]
        ETL["Motor Financeiro & MIS\nDecimal · Fuzzy Match · Conciliação"]
        STO["Persistência Segura\nEscrita Atômica · RLock · Cache TTL"]
    end

    subgraph Saidas["Entregas para Fechamento"]
        PAINEL["Painel Web Unificado\n9 Módulos + Logs em Tempo Real"]
        EXC["Fila de Exceções\nDivergências e Erros Isolados"]
        REL["Base Gerencial / DFC\nExcel Padronizado & Auditável"]
    end

    ERP --> SEC
    BCB --> SEC
    CHAIN --> SEC
    DRIVE --> ORQ
    SEC --> ORQ
    SEC --> ETL
    ORQ --> ETL
    ETL --> STO
    STO --> PAINEL
    STO --> EXC
    STO --> REL
```

---

## 3. Principais Entregas e Padrões de Engenharia

| Frente | Dor Sanada | Padrão Técnico Aplicado |
| :--- | :--- | :--- |
| **Tesouraria Cripto + PTAX** | Consulta manual em dezenas de carteiras e divergência tardia | Validação multi-rede (TRON/BTC/ETH), cache TTL 15 min, paridade oficial BCB (Tipo A/B) e alertas de conciliação |
| **Processamento OFX / Lotes** | Digitação item a item (~3 min/item) e risco de duplicidade | Processamento em lote (~100 itens/min), checagem de duplicidade e fila dedicada para exceções |
| **Ingestão Automática (Drive)** | Leitura de arquivo pela metade durante sync e reprocessamento | Detecção de estabilidade (`size` + `mtime`), reserva atômica `.processing` e quarentena `.error` |
| **Controladoria / Dimensões** | Categorias divergentes entre empresas e erro de centavos em rateios | Padronização com *fuzzy matching*, modo estritamente *read-only* nas bases e `Decimal(ROUND_HALF_UP)` |
| **Segurança & Confiabilidade** | Painel local exposto na LAN/VPN e risco de arquivo corrompido | `hmac.compare_digest`, anti-CSRF, anti-DNS Rebinding, anti-Path Traversal, `keyring` e escrita atômica |

---

## 4. Estrutura do Repositório

- [`docs/index.html`](docs/index.html) — Página portfólio interativa (tema dark) pronta para GitHub Pages.
- [`docs/arquitetura.md`](docs/arquitetura.md) — Diagramas detalhados dos fluxos de Tesouraria, Fila/Watcher e Orquestrador.
- [`docs/decisoes-engenharia.md`](docs/decisoes-engenharia.md) — Registro de decisões técnicas e problemas reais solucionados (deadlock, concorrência, precisão financeira, segurança).
- [`snippets/`](snippets/) — Trechos isolados e sanitizados de padrões reutilizáveis em Python:
  - [`atomic_write.py`](snippets/atomic_write.py) — Escrita atômica de arquivos + guarda contra *Path Traversal*.
  - [`api_security_guard.py`](snippets/api_security_guard.py) — Middleware Flask contra acesso LAN não autenticado, DNS Rebinding e CSRF.
  - [`file_watcher_queue.py`](snippets/file_watcher_queue.py) — Monitoramento seguro de pasta com estabilidade, reserva atômica e quarentena.
  - [`bcb_ptax_parity.py`](snippets/bcb_ptax_parity.py) — Regra oficial PTAX Tipo A vs Tipo B do Banco Central + retry progressivo.
  - [`crypto_validators.py`](snippets/crypto_validators.py) — Validação de endereços TRON/BTC/ETH + cache thread-safe com TTL.
  - [`api_throttle_retry.py`](snippets/api_throttle_retry.py) — Rate limiter por credencial com `time.monotonic()` e *connection pooling*.

---

## 5. Stack Utilizada

- **Backend & Automação:** Python, Flask, Waitress, Requests (`HTTPAdapter`), Pandas, OpenPyXL, Keyring, Flask-Limiter.
- **Integrações:** APIs REST de ERP, Banco Central (Olinda PTAX, SGS, Focus, Taxa de Juros) e APIs Multi-Blockchain.
- **Dados & Controladoria:** SQL, Excel avançado (Power Query, Power Pivot, VBA, DRE/DFC) e Power BI (visões básicas).
- **Frontend do Painel:** HTML5, CSS3 e JavaScript vanilla.
