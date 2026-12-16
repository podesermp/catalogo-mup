from django.contrib import admin
from django.db.models import Count, F, Q

from estoque.services import ST_DISPONIVEL, ST_ESTOQUE_BAIXO, ST_INDISPONIVEL
from produtos.models import Categoria, Produto


class CatalogoAdminSite(admin.AdminSite):
    index_template = "admin/dashboard.html"
    site_header = "MUP Catálogo — Administração"
    site_title = "MUP Catálogo"
    index_title = "Painel"

    def index(self, request, extra_context=None):
        produtos = Produto.objects.all()
        totais = produtos.aggregate(
            total=Count("id"),
            publicados=Count("id", filter=Q(publicado=True)),
            nao_publicados=Count("id", filter=Q(publicado=False)),
            sem_estoque=Count("id", filter=Q(quantidade_atual=0)),
            estoque_baixo=Count(
                "id",
                filter=Q(quantidade_atual__gt=0, quantidade_atual__lte=F("estoque_minimo")),
            ),
        )
        disponiveis = totais["total"] - totais["sem_estoque"] - totais["estoque_baixo"]

        extra = {
            "indicadores": {
                "total": totais["total"],
                "publicados": totais["publicados"],
                "nao_publicados": totais["nao_publicados"],
                "disponiveis": disponiveis,
                "estoque_baixo": totais["estoque_baixo"],
                "sem_estoque": totais["sem_estoque"],
                "categorias": Categoria.objects.count(),
            },
        }
        extra.update(extra_context or {})
        return super().index(request, extra_context=extra)
