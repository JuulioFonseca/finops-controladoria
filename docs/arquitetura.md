# Arquitetura do Hub de Automação Financeira

Este documento detalha os fluxos internos da arquitetura sem expor credenciais, entidades ou regras proprietárias.

## 1. Camadas da Aplicação

A aplicação segue separação clara entre **API HTTP (Blueprints Flask)**, **Core (segurança, estado e persistência)** e **Serviços de Domínio (ERP, BCB, Blockchain, Orquestração e Gerencial)**.

```mermaid
flowchart TD
    UI["Painel Web (HTML/CSS/JS)\nPolling de status + logs ao vivo"]
    WS["Waitress WSGI Server\n(Multi-thread · 8 workers)"]
    SEC["src/core/security.py\nLoopback · X-API-Key · Anti-CSRF · Limiter"]
    BP["Blueprints REST\nRelatórios · Lotes · Alteração · BCB · Cripto · Dimensões · Orquestrador"]
    SVC["Camada de Serviços\nThrottling · ThreadPoolExecutor · Retry/Backoff"]
    STO["src/core/storage.py\nRLock por arquivo · Cache mtime · Escrita Atômica"]

    UI --> WS --> SEC --> BP --> SVC --> STO
```

## 2. Fluxo de Ingestão Segura via Pasta Sincronizada (Watcher)

Um erro clássico ao monitorar pastas sincronizadas (como Google Drive ou OneDrive) é ler o arquivo enquanto ele ainda está sendo gravado ou processá-lo duas vezes. O fluxo abaixo elimina ambos os riscos:

```mermaid
sequenceDiagram
    participant Drive as Pasta Monitorada (Sync)
    participant Watcher as Fila Watcher (Thread Daemon)
    participant Validador as Validador de Lote
    participant Fila as Fila de Processamento

    Watcher->>Drive: Lista arquivos *.json
    Watcher->>Drive: Checa estabilidade (size + mtime em t0 e t0+400ms)
    alt Arquivo ainda mudando ou vazio
        Watcher-->>Watcher: Ignora e aguarda próximo ciclo
    else Arquivo estável
        Watcher->>Drive: Renomeia atomicamente para *.processing
        Watcher->>Validador: Lê (UTF-8-SIG / fallback Latin-1) e valida schema
        alt Lote inválido ou JSON corrompido
            Watcher->>Drive: Move para *_TIMESTAMP.json.error (quarentena)
        else Lote válido
            Watcher->>Fila: Enfileira atomicamente com UUID e timestamp
            Watcher->>Drive: Remove *.processing
        end
    end
```

## 3. Consolidação de Tesouraria Cripto + PTAX

```mermaid
flowchart LR
    W["Cadastro de Carteiras\n(TRON · BTC · ETH)"] --> V["Validação de Endereço\n(Base58 / Bech32 / Hex)"]
    V --> P["Coleta Paralela\n(ThreadPoolExecutor + Cache TTL 15m)"]
    PTAX["API BCB Olinda\n(PTAX Tipo A/B)"] --> C["Conversão Exata para BRL"]
    P --> C
    ERP["Saldos Registrados no ERP"] --> R["Motor de Conciliação"]
    C --> R
    R --> OK["Conciliado"]
    R --> WARN["Fila de Divergências\n(Revisão Humana)"]
```

## 4. Orquestrador Multiempresa

- Permite disparar rotinas combinadas (múltiplas entidades × múltiplos relatórios + cotações BCB + snapshot cripto) sob demanda ou por agendamento persistido em JSON atômico.
- Usa `ThreadPoolExecutor` com teto controlado (`MAX_CONCORRENCIA = 3`) e trava mútua (`TaskState.try_start`) para evitar concorrência destrutiva com extrações manuais em andamento.
- Reporta progresso fracionado por etapa em tempo real para o painel web.
