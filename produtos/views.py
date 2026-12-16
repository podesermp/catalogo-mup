from django.core.paginator import Paginator
from django.db.models import F, Prefetch, Q
from django.shortcuts import get_object_or_404, render

from estoque.services import ST_DISPONIVEL, ST_ESTOQUE_BAIXO, ST_INDISPONIVEL

from .models import Categoria, Produto, ProdutoImagem

# Rótulos públicos: nunca expõem a quantidade exata do estoque.
ROTULOS_PUBLICOS = {
    ST_DISPONIVEL: "Disponível",
    ST_ESTOQUE_BAIXO: "Últimas unidades",
    ST_INDISPONIVEL: "Indisponível",
}

ORDENACOES = {
    "recentes": "-criado_em",
    "antigos": "criado_em",
    "titulo": "titulo",
    # Produtos sem preço ("sob consulta") ficam sempre no fim da lista.
    "menor_preco": F("preco").asc(nulls_last=True),
    "maior_preco": F("preco").desc(nulls_last=True),
}


def _publicados():
    return (
        Produto.objects.filter(publicado=True)
        .select_related("categoria")
        .prefetch_related(Prefetch("imagens", queryset=ProdutoImagem.objects.order_by("-principal", "ordem", "criado_em")))
    )


def _com_rotulo(produtos):
    for produto in produtos:
        produto.situacao_publica = ROTULOS_PUBLICOS[produto.situacao_estoque]
    return produtos


def home(request):
    destaques = _com_rotulo(list(_publicados().filter(destaque=True)[:6]))
    recentes = _com_rotulo(list(_publicados()[:8]))
    categorias = Categoria.objects.filter(ativa=True)
    return render(
        request,
        "home.html",
        {
            "destaques": destaques,
            "recentes": recentes,
            "categorias": categorias,
            "meta_description": "Catálogo de produtos MUP: conheça os itens disponíveis, suas fotos e descrições.",
        },
    )


def lista(request):
    termo = request.GET.get("q", "").strip()[:100]
    categoria_slug = request.GET.get("categoria", "").strip()
    ordem = request.GET.get("ordem", "recentes")

    produtos = _publicados()
    if termo:
        produtos = produtos.filter(
            Q(titulo__icontains=termo)
            | Q(descricao__icontains=termo)
            | Q(marca__icontains=termo)
            | Q(codigo__iexact=termo)
        )
    categoria_atual = None
    if categoria_slug:
        categoria_atual = Categoria.objects.filter(slug=categoria_slug, ativa=True).first()
        if categoria_atual:
            produtos = produtos.filter(categoria=categoria_atual)
        else:
            produtos = produtos.none()

    produtos = produtos.order_by(ORDENACOES.get(ordem, "-criado_em"), "-id")
    pagina = Paginator(produtos, 12).get_page(request.GET.get("pagina"))
    pagina.object_list = _com_rotulo(list(pagina.object_list))

    return render(
        request,
        "produtos/lista.html",
        {
            "pagina": pagina,
            "termo": termo,
            "categorias": Categoria.objects.filter(ativa=True),
            "categoria_atual": categoria_atual,
            "ordem": ordem,
            "ordenacoes": [
                ("recentes", "Mais recentes"),
                ("antigos", "Mais antigos"),
                ("titulo", "Título (A–Z)"),
                ("menor_preco", "Menor preço"),
                ("maior_preco", "Maior preço"),
            ],
        },
    )


def detalhe(request, slug):
    # Produtos não publicados retornam 404: não aparecem nem são indexados.
    produto = get_object_or_404(_publicados(), slug=slug, publicado=True)
    imagens = list(produto.imagens.all())
    return render(
        request,
        "produtos/detalhe.html",
        {
            "produto": produto,
            "imagens": imagens,
            "situacao_publica": ROTULOS_PUBLICOS[produto.situacao_estoque],
            "meta_description": (produto.descricao or produto.titulo)[:155],
            "imagem_compartilhamento": imagens[0].arquivo.url if imagens else None,
        },
    )


def erro_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def erro_500(request):
    return render(request, "errors/500.html", status=500)
