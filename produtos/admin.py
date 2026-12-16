from django import forms
from django.contrib import admin
from django.db.models import F
from django.urls import reverse
from django.utils.html import format_html

from estoque.services import ST_DISPONIVEL, ST_ESTOQUE_BAIXO, ST_INDISPONIVEL, registrar_estoque_inicial

from .models import Categoria, Produto, ProdutoImagem
from .validators import validar_limite_imagens


class ProdutoImagemFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        total = 0
        for form in self.forms:
            if not hasattr(form, "cleaned_data"):
                continue
            if self.can_delete and self._should_delete_form(form):
                continue
            if form.cleaned_data.get("arquivo") or (form.instance.pk and form.instance.arquivo):
                total += 1
        validar_limite_imagens(total)


class ProdutoImagemInline(admin.TabularInline):
    model = ProdutoImagem
    formset = ProdutoImagemFormSet
    extra = 1
    max_num = 5
    fields = ("arquivo", "texto_alternativo", "ordem", "principal", "preview")
    readonly_fields = ("preview",)

    def preview(self, obj):
        if obj and obj.pk and obj.arquivo:
            return format_html(
                '<img src="{}" alt="" loading="lazy" style="height:60px;border-radius:6px;">',
                obj.arquivo.url,
            )
        return "—"

    preview.short_description = "Prévia"


class SituacaoEstoqueFilter(admin.SimpleListFilter):
    title = "situação do estoque"
    parameter_name = "situacao"

    def lookups(self, request, model_admin):
        return [
            (ST_DISPONIVEL, "Disponível"),
            (ST_ESTOQUE_BAIXO, "Estoque baixo"),
            (ST_INDISPONIVEL, "Indisponível"),
        ]

    def queryset(self, request, queryset):
        valor = self.value()
        if valor == ST_INDISPONIVEL:
            return queryset.filter(quantidade_atual=0)
        if valor == ST_ESTOQUE_BAIXO:
            return queryset.filter(quantidade_atual__gt=0, quantidade_atual__lte=F("estoque_minimo"))
        if valor == ST_DISPONIVEL:
            return queryset.filter(quantidade_atual__gt=F("estoque_minimo"))
        return queryset


class ProdutoAdminForm(forms.ModelForm):
    estoque_inicial = forms.IntegerField(
        label="Estoque inicial",
        min_value=0,
        required=False,
        initial=0,
        help_text="Registrado como entrada no histórico. Disponível apenas no cadastro.",
    )

    class Meta:
        model = Produto
        fields = "__all__"


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nome", "slug", "ativa")
    list_filter = ("ativa",)
    search_fields = ("nome",)
    prepopulated_fields = {"slug": ("nome",)}


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    form = ProdutoAdminForm
    inlines = [ProdutoImagemInline]
    list_display = (
        "miniatura",
        "titulo",
        "marca",
        "categoria",
        "preco",
        "situacao_admin",
        "publicado",
        "destaque",
        "criado_em",
    )
    list_editable = ("publicado", "destaque")
    list_filter = ("publicado", "destaque", "categoria", SituacaoEstoqueFilter)
    search_fields = ("titulo", "codigo", "marca", "descricao")
    list_select_related = ("categoria",)
    list_per_page = 25
    date_hierarchy = "criado_em"
    readonly_fields = ("slug", "quantidade_atual", "ultima_movimentacao", "situacao_admin", "links_estoque")

    fieldsets = (
        ("Identificação", {"fields": ("titulo", "slug", "codigo", "marca", "categoria")}),
        ("Preço e descrição", {"fields": ("preco", "descricao")}),
        ("Publicação", {"fields": ("publicado", "destaque")}),
        ("Estoque", {"fields": ("quantidade_atual", "estoque_minimo", "situacao_admin", "ultima_movimentacao", "links_estoque", "estoque_inicial")}),
    )

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if obj is not None:
            # Estoque inicial só existe no cadastro; depois, use movimentações.
            return [
                (nome, {**opcoes, "fields": tuple(c for c in opcoes["fields"] if c != "estoque_inicial")})
                for nome, opcoes in fieldsets
            ]
        return fieldsets

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            quantidade = form.cleaned_data.get("estoque_inicial") or 0
            registrar_estoque_inicial(obj, quantidade, request.user)

    def miniatura(self, obj):
        imagem = obj.imagem_principal
        if imagem:
            return format_html(
                '<img src="{}" alt="" loading="lazy" style="width:56px;height:56px;object-fit:cover;border-radius:8px;">',
                imagem.arquivo.url,
            )
        return "—"

    miniatura.short_description = "Imagem"

    def situacao_admin(self, obj):
        if obj.pk is None:
            return "—"
        rotulos = {
            ST_DISPONIVEL: ("Disponível", "#1b7f4b"),
            ST_ESTOQUE_BAIXO: ("Estoque baixo", "#b26a00"),
            ST_INDISPONIVEL: ("Indisponível", "#a4262c"),
        }
        texto, cor = rotulos[obj.situacao_estoque]
        return format_html('<span style="color:{};font-weight:600;">{}</span>', cor, texto)

    situacao_admin.short_description = "Situação"

    def links_estoque(self, obj):
        if obj.pk is None:
            return "Salve o produto para registrar movimentações."
        url_nova = reverse("admin:estoque_movimentacaoestoque_add") + f"?produto={obj.pk}"
        url_hist = reverse("admin:estoque_movimentacaoestoque_changelist") + f"?produto__id__exact={obj.pk}"
        return format_html(
            '<a href="{}">Registrar movimentação</a> &nbsp;|&nbsp; <a href="{}">Ver histórico</a>',
            url_nova,
            url_hist,
        )

    links_estoque.short_description = "Movimentações"
