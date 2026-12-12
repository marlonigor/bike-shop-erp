# UI Check: Bike Shop ERP

Data: 2026-12-12. Branch: `fix/ui-check-a11y`, criada a partir de `codex/dashboard-comparison`.

Regras usadas: `web-design-guidelines` (Vercel Web Interface Guidelines, commit `434b7f9`),
`ux-laws` (WCAG 2.2 AA), checklist da `frontend-design-deslop` e `ui-ux-pro-max`.

## Corrigido nesta branch

| Local | Problema | Correção |
|---|---|---|
| `static/css/accessibility.css` | `.form-group input:focus` e `.form-control:focus` zeravam o outline com especificidade maior que o anel global. O indicador restante era uma sombra a 1,26:1 | Anel de 3 px em `:focus-visible` para campos de formulário |
| `static/css/accessibility.css` | Tema claro herdava tokens do escuro: texto apagado 3,22:1, primária 3,26:1, anel de foco 2,24:1, sucesso 1,36:1, aviso 1,41:1, erro 2,9:1 | Tokens próprios do tema claro, alinhados aos já validados no `dashboard.css` |
| `static/css/accessibility.css` | Tema claro: barra lateral escura com texto escuro (cerca de 1,2:1) fora do dashboard | Barra lateral branca no tema claro |
| `static/css/accessibility.css` | Tema claro: `body` com gradiente escuro e cabeçalho translúcido escuro. O título #1a1a2e sumia | Fundo #f0f2f5 e cabeçalho branco |
| `static/css/accessibility.css` | Tema claro: campos com `color: #ffffff !important` sobre fundo claro. O texto digitado ficava invisível | Fundo branco, borda #6b6b85 e texto #1a1a2e |
| `static/css/accessibility.css` | 320 px: `.sidebar-collapsed .main-content` deixava 80 px vazios. Busca com `min-width: 280px` e botão do cabeçalho estouravam a tela (`scrollWidth` 409) | Margem zerada no mobile, busca flexível e botão mais compacto (`scrollWidth` 320) |
| `static/css/styles.css` | `transition: all` em 10 regras | Lista explícita de propriedades (`--transition-props`) |
| `static/css/styles.css` | Toast com curva elástica (overshoot) | Ease-out de 0,3 s sem overshoot |
| `templates/customers/customer_list.html`, `services/service_order_list.html`, `stock/stock_list.html` | Busca e filtro de depósito sem rótulo, anunciados só pelo placeholder | `<label class="sr-only">` ligado por `for`/`id`, além de `type="search"` |
| `templates/services/service_order_detail.html` | 9 rótulos do checklist e dos itens sem `for`, sem nomear os campos | `for="{{ campo.id_for_label }}"` |
| `templates/services/service_order_detail.html` | "Editar Inspeção" abria e fechava o formulário sem informar o estado | `aria-controls` e `aria-expanded` atualizado no clique |
| `templates/sales/partials/sale_success.html`, `services/service_order_receipt.html` | Botões de imprimir e recarregar sem `type` (enviariam o formulário se ficassem dentro de um) | `type="button"` |
| `templates/sales/pdv.html`, `stock/stock_movement.html` e outros | `...` em placeholders e estados de carregamento | Reticências tipográficas `…` |

## Contrastes medidos

| Par | Escuro | Claro antes | Claro depois |
|---|---|---|---|
| Texto secundário sobre o fundo | 9,7:1 | 5,96:1 | 8,29:1 |
| Texto apagado sobre o fundo | 5,28:1 | 3,22:1 (reprova) | 8,29:1 |
| Cor primária como texto | 5,36:1 | 3,26:1 (reprova) | 6,13:1 |
| Anel de foco | 7,82:1 | 2,24:1 (reprova) | 6,13:1 |
| Sucesso como texto | 12,89:1 | 1,36:1 (reprova) | 5,75:1 |
| Aviso como texto | 12,35:1 | 1,41:1 (reprova) | 6,29:1 |
| Erro como texto | 6,03:1 | 2,9:1 (reprova) | 6,66:1 |
| Borda dos campos (não textual, mínimo 3:1) | 1,25:1 (reprova) | — | 5,16:1 (#6b6b85 sobre branco) |
| Anel de foco sobre o campo branco | — | — | 6,87:1 |
| Texto branco sobre o botão primário, início do gradiente (#667eea) | 3,66:1 (reprova) | igual | igual |
| Texto branco sobre o botão primário, fim do gradiente (#764ba2) | 6,37:1 | igual | igual |

Fundo de referência: #0a0a1a no escuro e #f0f2f5 no claro. As cores com transparência foram
compostas sobre esse fundo antes do cálculo.

Ainda reprovam, e estão nas pendências: a borda dos campos no tema escuro e o texto branco
sobre o início do gradiente do botão primário.

## Testes feitos

- `bin/check`: build, mypy (60 arquivos sem erro), `manage.py check`, ruff e 177 testes passando.
- 9 testes de regressão novos em `core/tests/test_accessibility_templates.py`. Rodados contra o
  código antigo, 8 deles falharam (o nono, de layout mobile, falhou antes da sua correção), e todos passam
  com as correções.
- Navegador, tema claro, `/clientes/`: barra lateral, cabeçalho e título legíveis, e busca com rótulo.
- Navegador, tema claro, `/clientes/novo/`: texto digitado visível e anel de 3 px em #3f51b5.
- Navegador, tema escuro, só teclado: o skip link aparece e leva ao conteúdo, e os campos recebem anel de 3 px em #8b9ff5.
- 320 px em `/clientes/`: sem rolagem horizontal na página. A tabela rola dentro do próprio contêiner.

## Sem teste

- Leitor de tela real (NVDA ou VoiceOver): conferi só a árvore de acessibilidade.
- Zoom de 200% em páginas além de `/clientes/` e `/clientes/novo/`, em especial PDV e detalhe de OS.
- `prefers-reduced-motion`: a regra já existia e não foi alterada, e não emulei a preferência.

## Recomendação de redesign (não aplicada)

A checklist da `frontend-design-deslop` encontra vários sinais do visual padrão de IA:
- fonte Inter como única família;
- gradientes roxo e rosa (`#667eea`, `#f093fb`) e brilhos coloridos (`--shadow-glow`);
- glassmorphism decorativo (`backdrop-filter: blur(20px)` em cards e na barra lateral);
- fundo com pulso animado de 15 s, título com gradiente no texto e confete na venda.

Trocar isso muda a identidade visual do produto, o que é decisão de design e não correção. Se quiser,
o próximo passo é um `DESIGN.md` com direção própria (a `frontend-design-deslop` ou a `impeccable`
conduzem esse processo).

## Pendências (não corrigidas)

- Botão primário: texto branco sobre #667eea dá 3,66:1, abaixo de 4,5:1. Pela regra global, o
  WCAG vence a identidade visual. Proposta: começar o gradiente em #5a67d8 ou escurecer a primária,
  decisão que mexe na marca e fica para você aprovar.
- Borda dos campos no tema escuro: `rgba(255,255,255,0.1)` dá 1,25:1, abaixo dos 3:1 para componentes.
  Proposta: `rgba(255,255,255,0.4)` ou mais.
- Toasts somem em 3,5 s sem pausar ao passar o mouse ou focar (WCAG 2.2.1).
- Alpine.js vem da CDN com versão flutuante (`alpinejs@3.x.x`) e o HTMX sem SRI. É risco de estabilidade e de segurança.
- Confirmações nativas (`confirm()`) na OS. Funcionam, mas a conclusão da OS já usa um modal acessível próprio.
