from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import AJUSTE, ENTRADA, SAIDA, MovimentacaoEstoque
from .services import registrar_movimentacao


class MovimentacaoForm(forms.ModelForm):
    class Meta:
        model = MovimentacaoEstoque
        fields = ("produto", "tipo", "quantidade", "justificativa")
        labels = {"quantidade": "Quantidade (em ajustes, informe o novo saldo)"}

    def clean(self):
        cleaned = super().clean()
        produto = cleaned.get("produto")
        tipo = cleaned.get("tipo")
        quantidade = cleaned.get("quantidade")
        justificativa = (cleaned.get("justificativa") or "").strip()

        if tipo == AJUSTE and not justificativa:
            raise ValidationError("Ajustes exigem justificativa.")
        if produto and tipo == SAIDA and quantidade and quantidade > produto.quantidade_atual:
            raise ValidationError(
                f"Saldo insuficiente. Disponível para saída: {produto.quantidade_atual}."
            )
        return cleaned


@admin.register(MovimentacaoEstoque)
class MovimentacaoEstoqueAdmin(admin.ModelAdmin):
    form = MovimentacaoForm
    list_display = (
        "criado_em",
        "produto",
        "tipo",
        "quantidade",
        "quantidade_anterior",
        "quantidade_posterior",
        "responsavel",
    )
    list_filter = ("tipo", "criado_em")
    search_fields = ("produto__titulo", "produto__codigo", "justificativa")
    list_select_related = ("produto", "responsavel")
    readonly_fields = (
        "criado_em",
        "quantidade_anterior",
        "quantidade_posterior",
        "responsavel",
        "quantidade",
        "tipo",
        "produto",
        "justificativa",
    )
    date_hierarchy = "criado_em"
    list_per_page = 50

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("produto", "responsavel")

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return self.readonly_fields
        return ("criado_em", "quantidade_anterior", "quantidade_posterior", "responsavel")

    def get_fields(self, request, obj=None):
        if obj is None:
            return ("produto", "tipo", "quantidade", "justificativa")
        return ("criado_em", "produto", "tipo", "quantidade", "quantidade_anterior", "quantidade_posterior", "justificativa", "responsavel")

    def get_changeform_initial_data(self, request):
        iniciais = {}
        if request.GET.get("produto"):
            iniciais["produto"] = request.GET["produto"]
        if request.GET.get("tipo") in {ENTRADA, SAIDA, AJUSTE}:
            iniciais["tipo"] = request.GET["tipo"]
        return iniciais

    def has_change_permission(self, request, obj=None):
        # Histórico somente leitura: a tela de alteração vira visualização.
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if change:
            return
        try:
            movimento = registrar_movimentacao(
                produto_id=form.cleaned_data["produto"].pk,
                tipo=form.cleaned_data["tipo"],
                quantidade=form.cleaned_data["quantidade"],
                usuario=request.user,
                justificativa=form.cleaned_data.get("justificativa", ""),
            )
        except ValidationError as erro:
            self.message_user(request, " ".join(erro.messages), level=messages.ERROR)
            raise
        obj.pk = movimento.pk
        obj.quantidade_anterior = movimento.quantidade_anterior
        obj.quantidade_posterior = movimento.quantidade_posterior
        obj.responsavel = request.user
        obj.criado_em = movimento.criado_em

    def save_related(self, request, form, formsets, change):
        pass

    def response_add(self, request, obj, post_url_continue=None):
        self.message_user(request, "Movimentação registrada com sucesso.", level=messages.SUCCESS)
        return super().response_add(request, obj, post_url_continue)
