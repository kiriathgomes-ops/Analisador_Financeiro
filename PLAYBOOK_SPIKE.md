# PLAYBOOK SPIKE — Contexto, Regras e Retomada

> Documento vivo. Atualizar ao fim de cada sessão.
> Última atualização: 2026-10-26, sessão de blindagem Fase 2 (em andamento).

---

## PARTE 1 — REGRAS DO PROJETO (LEIA PRIMEIRO)

Sou desenvolvedor Python solo, construindo um ecossistema de análise financeira
e day trade para B3 (WIN / WDO). Trabalho com um agente IA em sessões longas.

**Regras que a IA deve seguir SEMPRE:**
1. **Não encerrar a sessão** sem eu pedir explicitamente.
2. **Sempre arquivos .py COMPLETOS** (nunca patches isolados, exceto quando eu pedir).
3. **Comandos com `--dry-run`**: mande o dry-run primeiro e **aguarde meu retorno**.
4. **Não use "provavelmente"** para classificar bug — confirme ou marque como **suspeita**.
5. **PowerShell quebra com aspas em f-string** — prefira scripts `.py` temporários.
6. **1 comando por vez**, aguarde meu retorno antes de mandar o próximo.
7. Se for mexer em arquivo que você não tem em mãos, **peça o código atual**.

---