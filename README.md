# NoteLab — controle de notebooks do laboratório

Sistema Django para a equipe do laboratório controlar empréstimos, baixas (notebooks quebrados) e agendamentos de notebooks, e gerar **relatórios de uso** para apresentações e reuniões.

A documentação técnica completa (arquitetura, fluxo de cada tela, regras de negócio e banco de dados) está em [docs/Documentacao_Tecnica_NoteLab.pdf](docs/Documentacao_Tecnica_NoteLab.pdf).

## Estrutura

```
laptop-management-system/
├── backend/                     Python / Django
│   ├── manage.py
│   ├── requirements.txt
│   ├── config/                  configurações, rotas principais, WSGI
│   └── app_laboratory/
│       ├── models.py            tabelas (Notebook, Emprestimo, Baixa, Agendamento)
│       ├── forms.py             validação dos formulários
│       ├── urls.py              endereço -> view
│       ├── views/               recebem o pedido HTTP e escolhem a página (uma por área)
│       ├── servicos/            regras de negócio (empréstimo, baixa, agenda, relatórios de uso...)
│       ├── templatetags/        tags {% icon %}, {% estilo_notebook %}, {% estilo_tipo %}, filtro porcento
│       ├── management/          comando popular_demo
│       ├── migrations/          histórico do banco
│       └── tests.py
├── frontend/                    HTML / CSS / JavaScript
│   ├── templates/               páginas (base.html, login, painel/, notebooks/, emprestimos/, agenda/, relatorios/, componentes/)
│   │   └── componentes/estilos.html   componentes do design system (.btn, .card, .pill...) via @apply
│   └── static/
│       ├── css/notelab.css      fonte, <dialog> e regras de impressão (o resto é Tailwind nos templates)
│       ├── js/                  main.js + módulos (interface, notebooks, agenda, graficos, utils) e tailwind.config.js
│       └── vendor/              Tailwind 3.4, Lucide (ícones), Chart.js e a fonte Inter, servidos localmente
└── docs/                        documentação em PDF
```

### Visual (design system)

O layout segue o design system "Moveflux": fundo `stone-200`, menu lateral e cards de destaque escuros (`stone-900`), cards brancos com `shadow-card`, destaque âmbar e cores por estado (verde = disponível, azul = emprestado, laranja = atrasado, vermelho = quebrado). Tudo é escrito com classes do **Tailwind** direto nos templates; os blocos repetidos (`btn`, `card`, `pill`, `tile`, `campo-input`...) estão em `templates/componentes/estilos.html`. Os tokens (fonte e sombras) ficam em `static/js/tailwind.config.js`.

O Tailwind roda no navegador (`vendor/tailwind-3.4.17.js`), então **não há etapa de build**: basta editar o template. O console do navegador mostra um aviso de que esse modo "não é para produção"; para um sistema interno do laboratório ele funciona bem.

O banco (`db.sqlite3`) e os arquivos coletados para produção (`staticfiles/`) ficam na raiz e não vão para o git.

## Funcionalidades

- **Painel**: indicadores (inventário, disponíveis, emprestados, quebrados, taxa de uso), alerta de devoluções atrasadas, agenda do dia, próximos 7 dias e feed de atividade.
- **Notebooks**: grade ou lista, filtros por status, busca instantânea, cadastro individual ou **em lote** (ex.: `NB-01` a `NB-30`), página de detalhe com histórico.
- **Empréstimos**: saída de **vários notebooks de uma vez**, devolução prevista, destaque de atrasados, histórico paginado e registro de quem entregou/recebeu.
- **Baixa de notebook quebrado**: exige motivo e a **senha do gerenciador**. O notebook fica em vermelho e sai de circulação até ser marcado como reparado.
- **Agenda**: calendário mensal (segunda a domingo) com barra de ocupação, **disponibilidade em tempo real** e bloqueio de reservas acima da capacidade. No dia, "Registrar retirada" abre o empréstimo já preenchido.
- **Relatório de uso** (`/relatorio/`): escolha um período (últimos 7/30 dias, mês, mês passado, semestre, ano ou datas livres) e veja:
  - saídas, horas de uso, pessoas atendidas e duração média, com **comparação com o período anterior**;
  - ocupação média por dia útil e pico, cobertura da frota, pontualidade das devoluções e disponibilidade;
  - gráficos de notebooks em uso por dia, saídas por dia da semana e por horário;
  - uso por tipo de agendamento, finalidades e quem mais usou; notebooks mais usados e **sem uso** no período;
  - aproveitamento das reservas da agenda e manutenção (quebras, reparos, tempo médio de reparo);
  - **destaques em frases prontas** para colar em slides (botão "Copiar texto").

  Para levar à reunião: **Imprimir / PDF** (layout próprio para impressão em A4) e **exportação CSV** (abre direto no Excel/Planilhas) em três formatos: resumo dos indicadores, uso por notebook e todos os empréstimos. As definições de cada número estão na própria página, em "Como calculamos", e em `servicos/relatorios.py`.

## Rodando localmente

```bash
python -m venv .venv
.venv\Scripts\activate              # Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
set DJANGO_DEBUG=1                  # Linux/macOS: export DJANGO_DEBUG=1
python manage.py migrate
python manage.py createsuperuser
python manage.py popular_demo       # opcional: dados fictícios (inclui ~90 dias de histórico para o relatório)
python manage.py runserver
```

Crie um usuário para cada gerenciador em `/admin/`.

## Testes

```bash
cd backend
python manage.py test app_laboratory
```

## Deploy (PythonAnywhere)

No **Bash console**, depois de atualizar o código:

```bash
cd ~/laptop-management-system && git pull
pip install -r backend/requirements.txt
cd backend
python manage.py migrate
python manage.py collectstatic --noinput
```

Na aba **Web**:

- **Source code**: `/home/bragadev50/laptop-management-system/backend`
- **Static files**: URL `/static/` → `/home/bragadev50/laptop-management-system/staticfiles`
- **WSGI configuration file**: o caminho adicionado ao `sys.path` deve terminar em `/backend`:

```python
import os, sys
path = '/home/bragadev50/laptop-management-system/backend'
if path not in sys.path:
    sys.path.insert(0, path)
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

Depois clique em **Reload**. No plano gratuito, entre na aba Web uma vez por mês e clique em **"Run until 1 month from today"**, senão o site expira.

Variáveis de ambiente: `DJANGO_SECRET_KEY` (recomendado em produção) e `DJANGO_DEBUG=1` (apenas em desenvolvimento).
