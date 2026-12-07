/* stats.js : contrôleur de la zone « Statistiques » de l'accueil.

   Communication page <-> serveur (fetch) :
     - on choisit une statistique  -> GET stats/fragment/?stat=...&v=...  (HTML renvoyé par Django)
     - le serveur renvoie le fragment _stat.html ; on remplace la zone SANS recharger la page.
   Si JavaScript est absent, le formulaire GET classique fonctionne quand même.

   Dans la zone : un <script type="application/json" id="donnees-stat"> (json_script) contient
   les données du graphique ; charts.js le dessine ; les boutons exportent en PNG / SVG. */
(function () {
    var zone = document.getElementById("stat-zone");
    var form = document.getElementById("form-stat");
    if (!zone || !form || typeof GraphEco === "undefined") { return; }

    function nomFichier(chart) {
        return "aackg_" + (chart.titre || "graphique").toLowerCase()
            .normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
    }

    function brancher() {
        var brut = document.getElementById("donnees-stat");
        var conteneur = document.getElementById("zone-graphique");
        var choixType = document.getElementById("type-graphique");
        if (!brut || !conteneur || !choixType) { return; }
        var chart = JSON.parse(brut.textContent);
        var svg;
        function tracer() { svg = GraphEco.dessiner(conteneur, chart, choixType.value); }
        choixType.addEventListener("change", tracer);
        tracer();
        document.getElementById("export-png").addEventListener("click", function () {
            GraphEco.exporterPNG(svg, nomFichier(chart), 2);
        });
        document.getElementById("export-svg").addEventListener("click", function () {
            GraphEco.exporterSVG(svg, nomFichier(chart));
        });
    }

    function charger() {
        var params = new URLSearchParams(new FormData(form));
        zone.setAttribute("aria-busy", "true");
        fetch(form.dataset.fragment + "?" + params.toString(), { headers: { "X-Requested-With": "fetch" } })
            .then(function (r) {
                if (!r.ok) { throw new Error("HTTP " + r.status); }
                return r.text();
            })
            .then(function (html) {
                zone.innerHTML = html;
                zone.removeAttribute("aria-busy");
                brancher();
                history.replaceState(null, "", "?" + params.toString() + "#stats");   // lien partageable
            })
            .catch(function (e) {
                zone.removeAttribute("aria-busy");
                zone.insertAdjacentHTML("afterbegin", '<p class="erreur">Chargement impossible (' + e.message + ').</p>');
            });
    }

    document.getElementById("choix").addEventListener("change", charger);
    form.addEventListener("submit", function (e) { e.preventDefault(); charger(); });
    brancher();
})();
