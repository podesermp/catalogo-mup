from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from produtos.models import Produto, calcular_situacao

from .models import AJUSTE, ENTRADA, SAIDA, MovimentacaoEstoque
from .services import registrar_estoque_inicial, registrar_movimentacao


class EstoqueTestBase(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user("operador", password="senha-forte-123", is_staff=True)
        self.produto = Produto.objects.create(titulo="Luminária Pêndulo", estoque_minimo=3, publicado=True)

    def mov(self, tipo, quantidade, justificativa=""):
        return registrar_movimentacao(
            produto_id=self.produto.pk, tipo=tipo, quantidade=quantidade, usuario=self.usuario, justificativa=justificativa
        )

    def recarregar(self):
        self.produto.refresh_from_db()
        return self.produto


class MovimentacaoServicoTest(EstoqueTestBase):
    def test_estoque_inicial_como_entrada(self):
        registrar_estoque_inicial(self.produto, 10, self.usuario)
        self.assertEqual(self.recarregar().quantidade_atual, 10)
        mov = MovimentacaoEstoque.objects.get()
        self.assertEqual(mov.tipo, ENTRADA)
        self.assertEqual((mov.quantidade_anterior, mov.quantidade_posterior), (0, 10))

    def test_entrada_acrescenta(self):
        self.mov(ENTRADA, 5)
        self.mov(ENTRADA, 7)
        self.assertEqual(self.recarregar().quantidade_atual, 12)

    def test_saida_diminui(self):
        self.mov(ENTRADA, 10)
        self.mov(SAIDA, 4)
        self.assertEqual(self.recarregar().quantidade_atual, 6)

    def test_saida_maior_que_saldo_bloqueada(self):
        self.mov(ENTRADA, 2)
        with self.assertRaises(ValidationError):
            self.mov(SAIDA, 3)
        self.assertEqual(self.recarregar().quantidade_atual, 2)
        self.assertEqual(MovimentacaoEstoque.objects.count(), 1)

    def test_nao_permite_estoque_negativo(self):
        with self.assertRaises(ValidationError):
            self.mov(SAIDA, 1)
        self.assertEqual(self.recarregar().quantidade_atual, 0)

    def test_ajuste_define_novo_saldo_e_registra_diferenca(self):
        self.mov(ENTRADA, 10)
        mov = self.mov(AJUSTE, 7, justificativa="Contagem física")
        self.assertEqual(self.recarregar().quantidade_atual, 7)
        self.assertEqual(mov.quantidade, 3)
        self.assertEqual((mov.quantidade_anterior, mov.quantidade_posterior), (10, 7))

    def test_ajuste_exige_justificativa(self):
        with self.assertRaises(ValidationError):
            self.mov(AJUSTE, 4, justificativa="   ")

    def test_quantidade_invalida_rejeitada(self):
        with self.assertRaises(ValidationError):
            self.mov(ENTRADA, 0)
        with self.assertRaises(ValidationError):
            self.mov(ENTRADA, -1)

    def test_historico_registra_usuario_e_data(self):
        mov = self.mov(ENTRADA, 3)
        self.assertEqual(mov.responsavel, self.usuario)
        self.assertIsNotNone(mov.criado_em)

    def test_saldo_bate_com_reprocessamento_do_historico(self):
        self.mov(ENTRADA, 20)
        self.mov(SAIDA, 5)
        self.mov(AJUSTE, 12, justificativa="Quebra")
        self.mov(ENTRADA, 3)
        saldo = 0
        for mov in MovimentacaoEstoque.objects.order_by("criado_em", "id"):
            self.assertEqual(mov.quantidade_anterior, saldo)
            saldo = mov.quantidade_posterior
        self.assertEqual(saldo, self.recarregar().quantidade_atual)

    def test_movimentacao_nao_pode_ser_alterada_nem_excluida(self):
        mov = self.mov(ENTRADA, 1)
        mov.quantidade = 99
        with self.assertRaises(PermissionDenied):
            mov.save()
        with self.assertRaises(PermissionDenied):
            mov.delete()


class SituacaoEstoqueTest(TestCase):
    def test_regras_de_situacao(self):
        self.assertEqual(calcular_situacao(0, 2), "INDISPONIVEL")
        self.assertEqual(calcular_situacao(1, 2), "ESTOQUE_BAIXO")
        self.assertEqual(calcular_situacao(2, 2), "ESTOQUE_BAIXO")
        self.assertEqual(calcular_situacao(3, 2), "DISPONIVEL")


class AdminEstoqueTest(EstoqueTestBase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import Permission

        permissao = Permission.objects.get(codename="add_movimentacaoestoque")
        self.usuario.user_permissions.add(permissao)
        self.client.force_login(self.usuario)
        registrar_estoque_inicial(self.produto, 8, self.usuario)

    def test_registro_via_admin_passa_pelo_servico(self):
        url = reverse("admin:estoque_movimentacaoestoque_add")
        resposta = self.client.post(url, {"produto": self.produto.pk, "tipo": SAIDA, "quantidade": 3, "justificativa": ""})
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(self.recarregar().quantidade_atual, 5)
        self.assertEqual(MovimentacaoEstoque.objects.last().responsavel, self.usuario)

    def test_admin_bloqueia_saida_acima_do_saldo(self):
        url = reverse("admin:estoque_movimentacaoestoque_add")
        resposta = self.client.post(url, {"produto": self.produto.pk, "tipo": SAIDA, "quantidade": 50, "justificativa": ""})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.recarregar().quantidade_atual, 8)

    def test_admin_exige_justificativa_em_ajuste(self):
        url = reverse("admin:estoque_movimentacaoestoque_add")
        resposta = self.client.post(url, {"produto": self.produto.pk, "tipo": AJUSTE, "quantidade": 4, "justificativa": ""})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.recarregar().quantidade_atual, 8)

    def test_historico_nao_pode_ser_excluido_pela_interface(self):
        mov = MovimentacaoEstoque.objects.get()
        url = reverse("admin:estoque_movimentacaoestoque_delete", args=[mov.pk])
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
        self.assertEqual(MovimentacaoEstoque.objects.count(), 1)

    def test_historico_nao_pode_ser_alterado_pela_interface(self):
        mov = MovimentacaoEstoque.objects.get()
        url = reverse("admin:estoque_movimentacaoestoque_change", args=[mov.pk])
        resposta = self.client.post(url, {"quantidade": 999})
        self.assertEqual(resposta.status_code, 403)
        mov.refresh_from_db()
        self.assertEqual(mov.quantidade, 8)
