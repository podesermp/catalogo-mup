import io

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from estoque.services import registrar_estoque_inicial

from .models import Categoria, Produto, ProdutoImagem
from .validators import validar_imagem, validar_limite_imagens


def imagem_png(nome="foto.png", tamanho=(20, 20)):
    buffer = io.BytesIO()
    Image.new("RGB", tamanho, (200, 100, 50)).save(buffer, format="PNG")
    return SimpleUploadedFile(nome, buffer.getvalue(), content_type="image/png")


class ProdutoBaseTest(TestCase):
    def criar(self, titulo, publicado=True, qtd=0, minimo=2, **extra):
        produto = Produto.objects.create(titulo=titulo, publicado=publicado, estoque_minimo=minimo, **extra)
        if qtd:
            usuario = get_user_model().objects.create_user(f"u{Produto.objects.count()}", password="x")
            registrar_estoque_inicial(produto, qtd, usuario)
            produto.refresh_from_db()
        return produto


class ProdutoModelTest(ProdutoBaseTest):
    def test_slug_gerado_e_unico(self):
        a = self.criar("Poltrona Concha")
        b = self.criar("Poltrona Concha")
        self.assertEqual(a.slug, "poltrona-concha")
        self.assertEqual(b.slug, "poltrona-concha-2")

    def test_slug_permanece_estavel_ao_editar_titulo(self):
        produto = self.criar("Luminária")
        produto.titulo = "Luminária Nova"
        produto.save()
        produto.refresh_from_db()
        self.assertEqual(produto.slug, "luminaria")

    def test_codigo_unico_quando_preenchido(self):
        self.criar("A", codigo="X-1")
        with self.assertRaises(Exception):
            self.criar("B", codigo="X-1")

    def test_limite_de_cinco_imagens(self):
        validar_limite_imagens(5)
        with self.assertRaises(ValidationError):
            validar_limite_imagens(6)

    def test_imagem_principal_unica_e_selecionada(self):
        produto = self.criar("Mesa")
        ProdutoImagem.objects.create(produto=produto, arquivo=imagem_png("a.png"), ordem=1)
        principal = ProdutoImagem.objects.create(produto=produto, arquivo=imagem_png("b.png"), ordem=2, principal=True)
        outra = ProdutoImagem.objects.create(produto=produto, arquivo=imagem_png("c.png"), ordem=3, principal=True)
        principal.refresh_from_db()
        self.assertFalse(principal.principal)
        self.assertEqual(produto.imagem_principal.pk, outra.pk)


class ValidacaoImagemTest(TestCase):
    def test_aceita_png_real(self):
        validar_imagem(imagem_png())

    def test_rejeita_extensao_nao_permitida(self):
        arquivo = SimpleUploadedFile("animacao.gif", b"GIF89a", content_type="image/gif")
        with self.assertRaises(ValidationError):
            validar_imagem(arquivo)

    def test_rejeita_arquivo_com_extensao_falsa(self):
        arquivo = SimpleUploadedFile("falso.png", b"<script>alert(1)</script>", content_type="image/png")
        with self.assertRaises(ValidationError):
            validar_imagem(arquivo)

    @override_settings(UPLOAD_IMAGEM_MAX_BYTES=100)
    def test_rejeita_arquivo_acima_do_limite(self):
        with self.assertRaises(ValidationError):
            validar_imagem(imagem_png(tamanho=(200, 200)))


class CatalogoPublicoTest(ProdutoBaseTest):
    def setUp(self):
        self.categoria = Categoria.objects.create(nome="Mobiliário")
        self.publicado = self.criar("Poltrona Concha", categoria=self.categoria, marca="MUP Studio", codigo="P-1", qtd=5, minimo=2)
        self.oculto = self.criar("Produto Oculto", publicado=False, qtd=3)
        self.esgotado = self.criar("Almofada Esgotada", qtd=0)

    def test_home_responde(self):
        self.assertEqual(self.client.get(reverse("produtos:home")).status_code, 200)

    def test_lista_nao_exibe_produtos_nao_publicados(self):
        resposta = self.client.get(reverse("produtos:lista"))
        self.assertContains(resposta, "Poltrona Concha")
        self.assertNotContains(resposta, "Produto Oculto")

    def test_busca_por_titulo_marca_e_codigo(self):
        url = reverse("produtos:lista")
        self.assertContains(self.client.get(url, {"q": "concha"}), "Poltrona Concha")
        self.assertContains(self.client.get(url, {"q": "MUP Studio"}), "Poltrona Concha")
        self.assertContains(self.client.get(url, {"q": "P-1"}), "Poltrona Concha")
        self.assertNotContains(self.client.get(url, {"q": "inexistente"}), "Poltrona Concha")

    def test_filtro_por_categoria(self):
        outra = Categoria.objects.create(nome="Iluminação")
        resposta = self.client.get(reverse("produtos:lista"), {"categoria": outra.slug})
        self.assertNotContains(resposta, "Poltrona Concha")

    def test_detalhe_de_produto_nao_publicado_retorna_404(self):
        url = reverse("produtos:detalhe", kwargs={"slug": self.oculto.slug})
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_detalhe_exibe_situacao_sem_quantidade_exata(self):
        url = reverse("produtos:detalhe", kwargs={"slug": self.publicado.slug})
        resposta = self.client.get(url)
        self.assertContains(resposta, "Disponível")
        self.assertNotContains(resposta, "quantidade")

    def test_produto_sem_estoque_aparece_como_indisponivel(self):
        url = reverse("produtos:detalhe", kwargs={"slug": self.esgotado.slug})
        self.assertContains(self.client.get(url), "Indisponível")

    def test_descricao_com_html_e_escapada(self):
        produto = self.criar("Vitrine", publicado=True, descricao="<script>alert('x')</script>\n\nSegundo parágrafo")
        resposta = self.client.get(reverse("produtos:detalhe", kwargs={"slug": produto.slug}))
        self.assertNotContains(resposta, "<script>alert")
        self.assertContains(resposta, "&lt;script&gt;")

    def test_sitemap_e_robots(self):
        sitemap = self.client.get("/sitemap.xml")
        self.assertContains(sitemap, "poltrona-concha")
        self.assertNotContains(sitemap, "produto-oculto")
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /admin/")

    def test_pagina_404_personalizada(self):
        self.assertEqual(self.client.get("/pagina-que-nao-existe/").status_code, 404)


class SegurancaAdminTest(TestCase):
    def test_admin_exige_login(self):
        resposta = self.client.get(reverse("admin:produtos_produto_changelist"))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/admin/login/", resposta["Location"])

    def test_usuario_comum_nao_acessa_admin(self):
        usuario = get_user_model().objects.create_user("comum", password="senha-forte-123", is_staff=False)
        self.client.force_login(usuario)
        resposta = self.client.get(reverse("admin:produtos_produto_changelist"))
        self.assertNotEqual(resposta.status_code, 200)


class PrecoTest(ProdutoBaseTest):
    def test_formatacao_padrao_brasileiro(self):
        from decimal import Decimal

        from .formatacao import formatar_preco

        self.assertEqual(formatar_preco(Decimal("2890")), "R$ 2.890,00")
        self.assertEqual(formatar_preco(Decimal("649.9")), "R$ 649,90")
        self.assertEqual(formatar_preco(Decimal("1234567.5")), "R$ 1.234.567,50")
        self.assertEqual(formatar_preco(Decimal("0")), "R$ 0,00")
        self.assertIsNone(formatar_preco(None))

    def test_detalhe_exibe_preco(self):
        from decimal import Decimal

        produto = self.criar("Luminária Arco", preco=Decimal("649.90"))
        resposta = self.client.get(reverse("produtos:detalhe", kwargs={"slug": produto.slug}))
        self.assertContains(resposta, "R$ 649,90")

    def test_card_exibe_preco(self):
        from decimal import Decimal

        self.criar("Mesa Redonda", preco=Decimal("1490"))
        resposta = self.client.get(reverse("produtos:lista"))
        self.assertContains(resposta, "R$ 1.490,00")

    def test_sem_preco_exibe_sob_consulta(self):
        produto = self.criar("Vaso Sem Preço")
        resposta = self.client.get(reverse("produtos:detalhe", kwargs={"slug": produto.slug}))
        self.assertContains(resposta, "Preço sob consulta")

    def test_ordenacao_por_preco_coloca_sem_preco_no_fim(self):
        from decimal import Decimal

        self.criar("Caro", preco=Decimal("900"))
        self.criar("Barato", preco=Decimal("50"))
        self.criar("Sem Preço")
        url = reverse("produtos:lista")

        menor = [p.titulo for p in self.client.get(url, {"ordem": "menor_preco"}).context["pagina"].object_list]
        self.assertLess(menor.index("Barato"), menor.index("Caro"))
        self.assertEqual(menor[-1], "Sem Preço")

        maior = [p.titulo for p in self.client.get(url, {"ordem": "maior_preco"}).context["pagina"].object_list]
        self.assertLess(maior.index("Caro"), maior.index("Barato"))
        self.assertEqual(maior[-1], "Sem Preço")

    def test_preco_negativo_rejeitado(self):
        from decimal import Decimal

        produto = self.criar("Item")
        produto.preco = Decimal("-1")
        with self.assertRaises(ValidationError):
            produto.full_clean()
