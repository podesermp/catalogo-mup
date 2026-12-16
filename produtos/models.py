from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from .formatacao import formatar_preco
from .validators import caminho_seguro_imagem, validar_imagem

# Situações de estoque. Calculadas automaticamente; nunca preenchidas à mão.
ST_DISPONIVEL = "DISPONIVEL"
ST_ESTOQUE_BAIXO = "ESTOQUE_BAIXO"
ST_INDISPONIVEL = "INDISPONIVEL"


def calcular_situacao(quantidade, estoque_minimo):
    if quantidade <= 0:
        return ST_INDISPONIVEL
    if quantidade <= estoque_minimo:
        return ST_ESTOQUE_BAIXO
    return ST_DISPONIVEL


class Categoria(models.Model):
    nome = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    ativa = models.BooleanField("ativa", default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "categoria"
        verbose_name_plural = "categorias"

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nome)[:140]
        super().save(*args, **kwargs)


class Produto(models.Model):
    titulo = models.CharField("título", max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    descricao = models.TextField("descrição", blank=True, help_text="Texto puro. Quebras de linha são preservadas.")
    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, null=True, blank=True, related_name="produtos"
    )
    marca = models.CharField(max_length=120, blank=True)
    codigo = models.CharField("código ou referência", max_length=60, unique=True, null=True, blank=True)
    preco = models.DecimalField(
        "preço (R$)",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Deixe em branco para exibir “Preço sob consulta”.",
    )
    destaque = models.BooleanField(default=False, help_text="Aparece na seção de destaques da página inicial.")
    publicado = models.BooleanField(default=False, help_text="Somente produtos publicados aparecem no catálogo.")
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    # Saldo: só pode ser alterado pelo serviço de estoque (estoque/services.py).
    quantidade_atual = models.PositiveIntegerField("quantidade atual", default=0, editable=False)
    estoque_minimo = models.PositiveIntegerField("estoque mínimo", default=0)
    ultima_movimentacao = models.DateTimeField("última movimentação", null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "produto"
        verbose_name_plural = "produtos"
        indexes = [models.Index(fields=["publicado", "criado_em"])]

    def __str__(self):
        return self.titulo

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.titulo)[:200] or "produto"
            slug, n = base, 2
            while Produto.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("produtos:detalhe", kwargs={"slug": self.slug})

    @property
    def preco_formatado(self):
        return formatar_preco(self.preco)

    @property
    def situacao_estoque(self):
        return calcular_situacao(self.quantidade_atual, self.estoque_minimo)

    @property
    def imagem_principal(self):
        # Usa self.imagens.all() para aproveitar o prefetch_related nas listagens.
        imagens = list(self.imagens.all())
        for imagem in imagens:
            if imagem.principal:
                return imagem
        return imagens[0] if imagens else None


class ProdutoImagem(models.Model):
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, related_name="imagens")
    arquivo = models.ImageField(
        "arquivo", upload_to=caminho_seguro_imagem, validators=[validar_imagem]
    )
    texto_alternativo = models.CharField("texto alternativo", max_length=200, blank=True)
    ordem = models.PositiveSmallIntegerField("ordem de exibição", default=0)
    principal = models.BooleanField("imagem principal", default=False)
    criado_em = models.DateTimeField("criado em", default=timezone.now, editable=False)

    class Meta:
        ordering = ["-principal", "ordem", "criado_em"]
        verbose_name = "imagem do produto"
        verbose_name_plural = "imagens do produto"

    def __str__(self):
        return f"{self.produto} ({self.ordem})"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Apenas uma imagem principal por produto.
        if self.principal:
            ProdutoImagem.objects.filter(produto=self.produto, principal=True).exclude(pk=self.pk).update(
                principal=False
            )
        if not self.texto_alternativo:
            ProdutoImagem.objects.filter(pk=self.pk).update(texto_alternativo=self.produto.titulo[:200])

    @property
    def alt(self):
        return self.texto_alternativo or self.produto.titulo
