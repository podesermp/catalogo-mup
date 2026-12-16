from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models
from django.utils import timezone

from produtos.models import Produto

ENTRADA = "ENTRADA"
SAIDA = "SAIDA"
AJUSTE = "AJUSTE"
TIPOS_MOVIMENTACAO = [
    (ENTRADA, "Entrada"),
    (SAIDA, "Saída"),
    (AJUSTE, "Ajuste de inventário"),
]


class MovimentacaoEstoque(models.Model):
    """Registro permanente de uma alteração de saldo.

    Não pode ser alterado nem excluído após criado. Crie sempre via
    estoque.services.registrar_movimentacao.
    """

    produto = models.ForeignKey(Produto, on_delete=models.PROTECT, related_name="movimentacoes")
    tipo = models.CharField(max_length=10, choices=TIPOS_MOVIMENTACAO)
    quantidade = models.PositiveIntegerField(
        "quantidade movimentada",
        help_text="Para ajustes, o sistema registra a diferença entre o saldo anterior e o novo.",
    )
    quantidade_anterior = models.PositiveIntegerField("saldo anterior")
    quantidade_posterior = models.PositiveIntegerField("saldo posterior")
    justificativa = models.TextField(blank=True)
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        related_name="movimentacoes_estoque",
        verbose_name="responsável",
    )
    criado_em = models.DateTimeField("data e hora", default=timezone.now, editable=False)

    class Meta:
        ordering = ["-criado_em", "-id"]
        verbose_name = "movimentação de estoque"
        verbose_name_plural = "movimentações de estoque"

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.quantidade} — {self.produto}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionDenied("Movimentações de estoque não podem ser alteradas.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Movimentações de estoque não podem ser excluídas.")
