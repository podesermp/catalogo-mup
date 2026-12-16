from decimal import Decimal


def formatar_preco(valor):
    """Formata em reais no padrão brasileiro: R$ 1.234,56. Retorna None se não houver preço."""
    if valor is None:
        return None
    valor = Decimal(valor).quantize(Decimal("0.01"))
    texto = f"{valor:,.2f}"  # 1,234.56
    texto = texto.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {texto}"
