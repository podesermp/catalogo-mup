from django.contrib.sitemaps import Sitemap

from .models import Produto


class ProdutoSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        # Somente produtos publicados entram no sitemap.
        return Produto.objects.filter(publicado=True)

    def lastmod(self, obj):
        return obj.atualizado_em

    def location(self, obj):
        return obj.get_absolute_url()
