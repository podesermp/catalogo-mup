"""Cria dados de demonstração para testar o visual do catálogo localmente.

Uso: python manage.py seed_demo
Não execute em produção.
"""
import io
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image, ImageDraw

from estoque.models import AJUSTE, SAIDA
from estoque.services import registrar_estoque_inicial, registrar_movimentacao
from produtos.models import Categoria, Produto, ProdutoImagem

CATEGORIAS = ["Mobiliário", "Iluminação", "Têxteis"]

PRODUTOS = [
    # titulo, categoria, marca, codigo, destaque, estoque_inicial, estoque_minimo, cor
    ("Poltrona Concha", "Mobiliário", "MUP Studio", "MUP-001", True, 8, 2, (120, 96, 80)),
    ("Mesa de Centro Arco", "Mobiliário", "MUP Studio", "MUP-002", True, 3, 4, (90, 110, 100)),
    ("Luminária Pêndulo", "Iluminação", "Lumen", "MUP-003", True, 12, 4, (210, 180, 120)),
    ("Abajur Cilindro", "Iluminação", "Lumen", "MUP-004", False, 5, 2, (160, 150, 140)),
    ("Manta de Linho Cru", "Têxteis", "Trama", "MUP-005", False, 20, 5, (220, 210, 190)),
    ("Almofada Bordada", "Têxteis", "Trama", "MUP-006", False, 0, 3, (180, 120, 130)),
]

PRECOS = {
    "MUP-001": Decimal("2890.00"),
    "MUP-002": Decimal("1490.00"),
    "MUP-003": Decimal("649.90"),
    "MUP-004": Decimal("279.00"),
    "MUP-005": Decimal("389.00"),
    "MUP-006": Decimal("129.00"),
}


def gerar_imagem(cor, rotulo, tamanho=(800, 1000)):
    imagem = Image.new("RGB", tamanho, cor)
    desenho = ImageDraw.Draw(imagem)
    largura, altura = tamanho
    desenho.rectangle([largura * 0.18, altura * 0.22, largura * 0.82, altura * 0.78], outline=(255, 255, 255), width=10)
    desenho.text((largura * 0.22, altura * 0.46), rotulo, fill=(255, 255, 255))
    buffer = io.BytesIO()
    imagem.save(buffer, format="JPEG", quality=88)
    return ContentFile(buffer.getvalue(), name=f"{rotulo.lower().replace(' ', '-')}.jpg")


class Command(BaseCommand):
    help = "Cria categorias, produtos e imagens de demonstração."

    @transaction.atomic
    def handle(self, *args, **options):
        usuario = get_user_model().objects.filter(is_superuser=True).first()

        categorias = {}
        for nome in CATEGORIAS:
            categorias[nome], _ = Categoria.objects.get_or_create(nome=nome)

        for titulo, cat, marca, codigo, destaque, estoque, minimo, cor in PRODUTOS:
            if Produto.objects.filter(codigo=codigo).exists():
                continue
            produto = Produto.objects.create(
                titulo=titulo,
                preco=PRECOS[codigo],
                descricao=f"{titulo} da linha {marca}.\n\nAcabamento cuidadoso e materiais selecionados para uso diário.",
                categoria=categorias[cat],
                marca=marca,
                codigo=codigo,
                destaque=destaque,
                publicado=True,
                estoque_minimo=minimo,
            )
            for ordem in range(3):
                ProdutoImagem.objects.create(
                    produto=produto,
                    arquivo=gerar_imagem(cor, f"{titulo} {ordem + 1}"),
                    ordem=ordem,
                    principal=(ordem == 0),
                )
            if usuario:
                registrar_estoque_inicial(produto, estoque, usuario)

        # Um ajuste e uma saída para o histórico aparecer preenchido no admin.
        if usuario:
            ref = Produto.objects.filter(codigo="MUP-001").first()
            if ref and ref.quantidade_atual >= 2:
                registrar_movimentacao(produto_id=ref.pk, tipo=SAIDA, quantidade=2, usuario=usuario, justificativa="Venda de demonstração")
            ref = Produto.objects.filter(codigo="MUP-003").first()
            if ref:
                registrar_movimentacao(produto_id=ref.pk, tipo=AJUSTE, quantidade=10, usuario=usuario, justificativa="Conferência de inventário")

        self.stdout.write(self.style.SUCCESS(f"Dados de demonstração criados: {Produto.objects.count()} produtos."))
