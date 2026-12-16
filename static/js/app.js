// Galeria do detalhe: troca por clique nas miniaturas e navegação por toque (swipe).
(function () {
  function iniciarGaleria(galeria) {
    var principal = galeria.querySelector("[data-galeria-principal]");
    var miniaturas = Array.prototype.slice.call(galeria.querySelectorAll(".galeria__miniatura"));
    if (!principal || miniaturas.length === 0) return;

    var indice = 0;

    function mostrar(novo) {
      if (novo < 0) novo = miniaturas.length - 1;
      if (novo >= miniaturas.length) novo = 0;
      indice = novo;
      var alvo = miniaturas[indice];
      principal.src = alvo.getAttribute("data-src");
      principal.alt = alvo.getAttribute("data-alt") || "";
      miniaturas.forEach(function (m, i) {
        m.classList.toggle("is-ativa", i === indice);
        if (i === indice) m.setAttribute("aria-current", "true");
        else m.removeAttribute("aria-current");
      });
    }

    miniaturas.forEach(function (m, i) {
      m.addEventListener("click", function () { mostrar(i); });
    });

    var inicioX = null;
    var area = principal.parentElement;
    area.addEventListener("touchstart", function (e) {
      inicioX = e.touches[0].clientX;
    }, { passive: true });
    area.addEventListener("touchend", function (e) {
      if (inicioX === null) return;
      var dx = e.changedTouches[0].clientX - inicioX;
      inicioX = null;
      if (Math.abs(dx) > 40) mostrar(indice + (dx < 0 ? 1 : -1));
    });
  }

  document.querySelectorAll("[data-galeria]").forEach(iniciarGaleria);
})();
