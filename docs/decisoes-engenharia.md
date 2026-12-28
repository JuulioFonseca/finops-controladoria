# Decisões de Engenharia & Bastidores Técnicos

Em automação financeira, **funcionar no caminho feliz não basta**. Abaixo estão decisões reais tomadas para garantir confiabilidade em produção, integridade de dados e segurança operacional.

---

## 1. Por que Escrita Atômica em JSON e Excel?

**Problema:** Se o computador reiniciar, o servidor for encerrado ou o usuário tentar abrir uma planilha/JSON exatamente no meio de uma gravação direta (`open(path, "w")`), o arquivo pode ficar truncado (0 bytes ou JSON quebrado), corrompendo filas ou históricos.

**Decisão:** Toda persistência crítica grava primeiro em um arquivo temporário no mesmo diretório (`tempfile.mkstemp(dir=pasta)`) e, somente após o flush completo, executa `os.replace(tmp_path, destino)`. Como `os.replace` é atômico no mesmo sistema de arquivos, o destino nunca fica pela metade.

- Ver padrão sanitizado: [`snippets/atomic_write.py`](../snippets/atomic_write.py)

---

## 2. Protegendo um Painel Local que Roda na Rede da Empresa

**Problema:** Aplicações Flask locais frequentemente rodam em `0.0.0.0` para facilitar o uso interno, mas sem controles adicionais ficam expostas a:
- Acessos não autorizados pela rede local (LAN/VPN);
- Ataques de **DNS Rebinding** mirando `localhost`;
- Requisições **CSRF** disparadas por outra aba do navegador contra rotas `POST/PUT/DELETE`;
- *Timing attacks* na comparação ingênua de chaves (`==`).

**Decisão:** Implementação de um `before_request` global combinando:
1. Verificação de IP *loopback* real via biblioteca `ipaddress` (incluindo endereços IPv4-mapped em IPv6);
2. Exigência obrigatória de `X-API-Key` para qualquer origem não-loopback, validada em tempo constante com `hmac.compare_digest`;
3. Validação estrita do header `Host` contra *DNS Rebinding*;
4. Checagem de `Origin`/`Referer` em métodos de escrita;
5. Rate limiting (`flask-limiter`) com isenção seletiva apenas para endpoints `GET` de polling de progresso.

- Ver padrão sanitizado: [`snippets/api_security_guard.py`](../snippets/api_security_guard.py)

---

## 3. Evitando Deadlock entre Locks de Cache e Locks de Arquivo

**Problema:** Em servidores multi-thread (Waitress com 8 threads + Watcher + Orquestrador), reutilizar um único `threading.Lock()` não reentrante para proteger o cache em memória e o registro de locks de arquivo gerava *deadlock* quando uma rotina de cache chamava `ler_json()`, travando toda a aplicação.

**Decisão:**
- Segregação de locks por responsabilidade (`RLock` dedicado para caches e `RLock` por caminho canônico de arquivo);
- Cache de JSON invalidado automaticamente pelo `mtime_ns` do arquivo em disco (evita reler disco em requisições repetidas sem servir dado obsoleto).

---

## 4. Precisão Financeira: `Decimal` em vez de `float`

**Problema:** Em rateios gerenciais, consolidações de DFC e somatórios de centenas de lançamentos, o tipo `float` binário (IEEE 754) acumula resíduos decimais (`0.1 + 0.2 = 0.30000000000000004`) que causam divergências de R$ 0,01 no fechamento contábil.

**Decisão:** Uso sistemático de `decimal.Decimal` com arredondamento financeiro explícito (`ROUND_HALF_UP`) em cálculos de rateio e consolidação gerencial, além de modo estritamente *read-only* sobre as planilhas-fonte extraídas do ERP.

---

## 5. Resiliência com APIs Externas (ERP, BCB e Blockchains)

**Problema:** APIs de ERP bloqueiam bursts rápidos por chave de acesso (HTTP 429) e APIs governamentais/blockchain apresentam instabilidades pontuais (502/503/timeout). Além disso, no Banco Central, moedas **Tipo A** e **Tipo B** têm fórmulas inversas de paridade contra o USD.

**Decisão:**
- **Throttle por credencial** usando `time.monotonic()` (imune a ajustes do relógio do sistema);
- **Connection pooling** via `requests.Session()` + `HTTPAdapter`;
- **Retry com backoff progressivo** em erros transitórios (429/5xx);
- **Mapeamento explícito da classificação oficial PTAX (Tipo A vs Tipo B)** para conversão correta de moedas cruzadas.

- Ver padrões sanitizados: [`snippets/api_throttle_retry.py`](../snippets/api_throttle_retry.py) e [`snippets/bcb_ptax_parity.py`](../snippets/bcb_ptax_parity.py)
