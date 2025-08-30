# Publicação no Azure (Web App for Containers)

## Pré-requisitos
- **Azure CLI** (az) autenticado (`az login`)
- **Azure Subscription** com permissão para criar recursos
- **Azure Container Registry (ACR)** ou Docker Hub

## Passo 1 — Build e push da imagem
```bash
# Vars
ACR_NAME=meuacr123
IMAGE=coord-escolar-mvp
TAG=v1
RESOURCE_GROUP=rg-coordenacao
LOCATION=brazilsouth

# Criar ACR (se ainda não existir)
az group create -n $RESOURCE_GROUP -l $LOCATION
az acr create -g $RESOURCE_GROUP -n $ACR_NAME --sku Basic
az acr login -n $ACR_NAME

# Build e push (no ACR, server-side)
az acr build -r $ACR_NAME -t $IMAGE:$TAG .
```

## Passo 2 — Web App for Containers
```bash
APP_NAME=coord-escolar-web
REGISTRY=$(az acr show -n $ACR_NAME --query loginServer -o tsv)
IMG_FQ=$(echo $REGISTRY/$IMAGE:$TAG)

az appservice plan create -g $RESOURCE_GROUP -n plan-coord --is-linux --sku B1
az webapp create -g $RESOURCE_GROUP -p plan-coord -n $APP_NAME -i $IMG_FQ

# Configura variáveis de ambiente
az webapp config appsettings set -g $RESOURCE_GROUP -n $APP_NAME --settings   SECRET_KEY=$(python - <<<'import secrets;print(secrets.token_urlsafe(32))')   ENABLE_EASY_AUTH=1   COORD_GROUP_ID=GUID_DO_GRUPO_COORD   DIR_GROUP_ID=GUID_DO_GRUPO_DIRETOR

# Armazenamento para uploads (recomendado)
# az webapp config storage-account add -g $RESOURCE_GROUP -n $APP_NAME #   --custom-id uploads --storage-type AzureFiles --account-name <conta> #   --share-name <share> --access-key <key> --mount-path /app/uploads
```

## Passo 3 — Autenticação com Microsoft Entra ID (Easy Auth)
No Portal do Azure, em **Web App > Authentication**:
1. **Add Identity Provider** → **Microsoft**
2. **Create new app registration** (ou selecione uma existente)
3. Habilite **Require authentication**
4. Em **Token Store/Claims**, inclua **Group claims**
5. Opcional: restrinja acesso a grupos de Professores/Coordenação/Direção

O App Service enviará `X-MS-CLIENT-PRINCIPAL` que o app consome para logar e mapear papéis.

## Próximos passos (produção)
- Migrar **SQLite → Azure SQL** (SQLAlchemy `mssql+pyodbc`) e usar **Azure Blob Storage** para anexos
- Monitoramento: **Application Insights**
- CI/CD (GitHub Actions ou Azure DevOps)
