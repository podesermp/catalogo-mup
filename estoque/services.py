"""Camada única de operações de estoque.

Toda alteração de saldo passa por registrar_movimentacao. Views e Django Admin
não alteram Produto.quantidade_atual diretamente.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from produtos.models import ST_DISPONIVEL, ST_ESTOQUE_BAIXO, ST_INDISPONIVEL, Produto

from .models import AJUSTE, ENTRADA, SAIDA, MovimentacaoEstoque

__all__ = [
    "ST_DISPONIVEL",
    "ST_ESTOQUE_BAIXO",
    "ST_INDISPONIVEL",
    "registrar_movimentacao",
    "registrar_estoque_inicial",
]


def registrar_movimentacao(*, produto_id, tipo, quantidade, usuario, justificativa=""):
    """Registra entrada, saída ou ajuste de forma atômica e concorrente-segura.

    Para AJUSTE, `quantidade` é o novo saldo físico (não a diferença).
    """
    if tipo not in {ENTRADA, SAIDA, AJUSTE}:
        raise ValidationError("Tipo de movimentação inválido.")

    try:
        quantidade = int(quantidade)
    except (TypeError, ValueError):
        raise ValidationError("A quantidade deve ser um número inteiro.")

    if quantidade < 0:
        raise ValidationError("A quantidade não pode ser negativa.")
    if tipo in {ENTRADA, SAIDA} and quantidade == 0:
        raise ValidationError("A quantidade deve ser maior que zero.")

    justificativa = (justificativa or "").strip()
    if tipo == AJUSTE and not justificativa:
        raise ValidationError("Ajustes exigem justificativa.")

    with transaction.atomic():
        # Bloqueia a linha do produto até o fim da transação (PostgreSQL).
        produto = Produto.objects.select_for_update().get(pk=produto_id)
        anterior = produto.quantidade_atual

        if tipo == ENTRADA:
            posterior = anterior + quantidade
            movimentada = quantidade
        elif tipo == SAIDA:
            if quantidade > anterior:
                raise ValidationError(
                    f"Saldo insuficiente. Disponível para saída: {anterior}."
                )
            posterior = anterior - quantidade
            movimentada = quantidade
        else:  # AJUSTE
            posterior = quantidade
            movimentada = abs(posterior - anterior)

        agora = timezone.now()
        movimento = MovimentacaoEstoque.objects.create(
            produto=produto,
            tipo=tipo,
            quantidade=movimentada,
            quantidade_anterior=anterior,
            quantidade_posterior=posterior,
            justificativa=justificativa,
            responsavel=usuario if getattr(usuario, "is_authenticated", False) else None,
            criado_em=agora,
        )
        produto.quantidade_atual = posterior
        produto.ultima_movimentacao = agora
        produto.save(update_fields=["quantidade_atual", "ultima_movimentacao", "atualizado_em"])

    return movimento


def registrar_estoque_inicial(produto, quantidade, usuario):
    """Estoque inicial é registrado como ENTRADA, conforme as regras de negócio."""
    if quantidade and quantidade > 0:
        return registrar_movimentacao(
            produto_id=produto.pk,
            tipo=ENTRADA,
            quantidade=quantidade,
            usuario=usuario,
            justificativa="Estoque inicial",
        )
    return None
