# catalogo-mup

Catálogo digital de produtos da MUP, com área pública responsiva e painel administrativo para cadastro, imagens e controle de estoque.

> Não é um comércio eletrônico. Não há carrinho, checkout, pagamentos, pedidos nem cálculo de frete. Os visitantes não veem preços nem a quantidade exata do estoque.

## Tecnologias

- Python 3 e Django 5.1
- PostgreSQL em produção; SQLite em desenvolvimento
- Bootstrap 5, HTML5, CSS3 e JavaScript puro
- Pillow (validação de imagens), Gunicorn, WhiteNoise, dj-database-url, python-dotenv

## Estrutura

```
config/        configurações, URLs, WSGI/ASGI e site administrativo (dashboard)
produtos/      categorias, produtos, imagens, catálogo público, sitemap e testes
estoque/       movimentações (entrada, saída, ajuste), serviço de estoque e testes
templates/     base, home, listagem, detalhe, dashboard do admin e páginas de erro
static/        CSS mobile first e JavaScript da galeria
build.sh       script de build do Render
```

## Instalação local

Pré-requisito: Python 3.11 ou superior.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # em desenvolvimento, DEBUG=1 já vem definido
```

Sem `DATABASE_URL`, o projeto usa SQLite (`db.sqlite3`).

### Banco e superusuário

```bash
python manage.py migrate
python manage.py createsuperuser
```

### Dados de demonstração (apenas local)

```bash
python manage.py seed_demo
```

Cria 3 categorias e 6 produtos com 3 imagens cada (geradas automaticamente), estoque inicial e algumas movimentações. Requer um superusuário já criado. Não execute em produção.

### Executar

```bash
python manage.py runserver
```

- Catálogo: http://localhost:8000/
- Painel administrativo: http://localhost:8000/admin/

## Visualizar a interface

1. Rode `python manage.py seed_demo` (após criar o superusuário).
2. Abra http://localhost:8000/ no navegador.
3. Para testar o layout mobile, abra as ferramentas de desenvolvedor (F12), ative o modo de dispositivo e use larguras como 360px, 390px, 768px e 1440px.
4. Para testar o painel, entre em http://localhost:8000/admin/ com o superusuário.

## Uso do painel

### Produtos
- Cadastre em **Produtos › Adicionar**. Título, marca, código, categoria, descrição, destaque e publicação.
- O **slug** é gerado a partir do título na primeira vez e não muda ao renomear o produto.
- O **código** é opcional, mas quando preenchido deve ser único.
- Produtos não publicados não aparecem no catálogo nem no sitemap, e a página deles responde 404.
- O campo **Estoque inicial** existe apenas no cadastro e é registrado como entrada.

### Imagens
- Até **5 imagens por produto**, em JPEG, PNG ou WebP, com no máximo **5 MB** cada.
- Marque uma como **imagem principal**: ela aparece nos cards. Só uma pode ser principal.
- A validação confere o conteúdo real do arquivo, não apenas a extensão. Os nomes são gerados aleatoriamente.

### Estoque
- O saldo não pode ser editado diretamente no produto. Toda alteração passa por **Movimentações de estoque › Adicionar**.
- **Entrada**: soma ao saldo.
- **Saída**: subtrai do saldo. Não permite saldo negativo.
- **Ajuste**: define o novo saldo físico. A justificativa é obrigatória.
- O histórico guarda saldo anterior, saldo posterior, responsável, data e hora. Movimentações não podem ser alteradas nem excluídas.
- Situação do estoque, calculada automaticamente:
  - **Disponível**: saldo maior que o mínimo.
  - **Estoque baixo** (público: "Últimas unidades"): saldo entre 1 e o mínimo.
  - **Indisponível**: saldo zero.

### Dashboard
A página inicial do painel mostra totais de produtos, publicados, disponíveis, estoque baixo e sem estoque, além de atalhos para cadastrar produtos, registrar entradas e saídas e consultar o histórico.

## Testes

```bash
python manage.py test produtos estoque
python manage.py check
```

Os testes cobrem produtos e slugs, validação e limite de imagens, busca e filtros, visibilidade de produtos não publicados, regras de estoque (entrada, saída, ajuste, saldo negativo, histórico, imutabilidade), consistência do saldo e restrições do painel.

## Variáveis de ambiente

| Variável | Obrigatória | Descrição |
|---|---|---|
| `SECRET_KEY` | Sim (produção) | Chave secreta do Django. Gere uma nova. |
| `DEBUG` | Não | `1` apenas em desenvolvimento. Padrão: desligado. |
| `DATABASE_URL` | Sim (produção) | URL do PostgreSQL. Sem ela, usa SQLite. |
| `ALLOWED_HOSTS` | Sim (produção) | Domínios separados por vírgula, ex.: `mup.onrender.com`. |
| `CSRF_TRUSTED_ORIGINS` | Sim (produção) | Origens com `https://`, separadas por vírgula. |
| `SITE_URL` | Recomendada | URL pública, usada no sitemap e no robots.txt. |
| `SECURE_HSTS_SECONDS` | Não | Padrão 3600. Aumente após validar o HTTPS. |
| `SECURE_SSL_REDIRECT` | Não | Padrão ligado em produção. |

Gere uma chave segura com:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

## Armazenamento de imagens

O filesystem do Render é temporário: arquivos enviados são perdidos a cada deploy ou reinício. Por isso, **em produção as imagens precisam de armazenamento externo persistente**, como Cloudinary ou um bucket S3 compatível.

Esta versão ainda grava as imagens na pasta `media/`, adequada apenas para desenvolvimento. A integração com o serviço escolhido é uma **pendência**. Ao configurá-la, defina `STORAGES["default"]` em `config/settings.py` com a biblioteca do provedor, e as credenciais como variáveis de ambiente.

## Segurança em produção

`python manage.py check --deploy` retorna dois avisos sobre HSTS (`SECURE_HSTS_INCLUDE_SUBDOMAINS` e `SECURE_HSTS_PRELOAD`). Eles ficam desligados de propósito: incluir subdomínios afetaria todos os serviços do mesmo domínio, e no `onrender.com` isso alcançaria outros serviços. Ative apenas se for dono do domínio e tiver certeza de que todos os subdomínios usam HTTPS.

## Deploy no Render

1. **PostgreSQL**: crie uma instância no Render e copie a *Internal Database URL* para `DATABASE_URL`.
2. **Web Service**: conecte o repositório e use:
   - Build command: `./build.sh`
   - Start command: `gunicorn config.wsgi:application`
3. **Variáveis de ambiente**: configure `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SITE_URL` e as do armazenamento de imagens. Não defina `DEBUG`.
4. **Primeiro superusuário**: abra o *Shell* do serviço no Render e execute `python manage.py createsuperuser`.
5. **Verificação**: rode `python manage.py check --deploy` no shell do serviço.

O `build.sh` instala dependências, coleta os arquivos estáticos (WhiteNoise) e aplica as migrações.

## Rotina de manutenção

- Após cada deploy, confira a home, uma página de produto e o painel.
- Revise produtos com estoque baixo no dashboard.
- Use **ajustes com justificativa** para corrigir divergências de inventário, nunca edições diretas.
- Não apague nem tente alterar movimentações: o sistema não permite.

## Backups do banco de dados

O histórico de estoque está no PostgreSQL, então ele precisa de backup.

- No Render, use os backups automáticos do banco e avalie o plano que mantém retenção adequada.
- Para um backup manual: `pg_dump "$DATABASE_URL" -Fc -f mup-$(date +%F).dump`
- Teste a restauração periodicamente em um banco separado: `pg_restore -d <url_de_teste> mup-AAAA-MM-DD.dump`

## Pendências conhecidas

- Integração com armazenamento externo de imagens (Cloudinary ou S3) ainda não configurada.
- Cache não implementado; as consultas já usam `select_related` e `prefetch_related`.
- Testes de responsividade foram feitos com capturas nas larguras 390px e 1440px. As larguras 360px, 768px e 1024px devem ser conferidas manualmente.
- Em concorrência extrema pelo admin, o erro de saldo pode aparecer como página 500 em vez de mensagem de erro. O serviço bloqueia a operação corretamente.
