# Coordenação Escolar – MVP de Gerenciamento de Planos de Aula

Este é um MVP (produto mínimo viável) de um sistema web para controle da coordenação escolar e gerenciamento de planos de aula.

## Recursos
- Perfis: **professor**, **coordenador**, **diretor**
- CRUD de Planos de Aula (com objetivos, BNCC, metodologia, recursos, avaliação)
- Workflow: rascunho → enviado → aprovado/reprovado (com comentário)
- Comentários por plano
- Upload de anexos (PDF, Office e imagens)
- Dashboard e listagem

## Tecnologias
- Python 3.10+
- Flask, SQLAlchemy, Flask-Login
- SQLite (arquivo `database.db`)

## Como executar
1. **Crie o ambiente**
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
python app.py
```
2. **Acesse**: http://127.0.0.1:5000

Usuários demo:
- Professor: `ana@escola.local` / **senha:** `senha123`
- Coordenador: `bruno@escola.local` / **senha:** `senha123`
- Diretor: `carla@escola.local` / **senha:** `senha123`

## Próximos passos sugeridos
- Autenticação integrada ao Microsoft Entra ID (Easy Auth) – já suportado via `ENABLE_EASY_AUTH=1`
- Versionamento completo de planos e histórico de alterações
- Integração com Microsoft Teams (notificações) e OneDrive/SharePoint para anexos
- Relatórios e KPIs (Power BI)
- Multi-escola e multi-unidade com permissões avançadas
- Exportação para PDF / Word do plano de aula
- Campos adicionais (tempo estimado, estratégias de inclusão, avaliação diagnóstica, etc.)

> **Atenção LGPD:** ajuste políticas de retenção e perfis de acesso conforme a legislação.
