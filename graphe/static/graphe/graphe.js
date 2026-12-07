/* Dessine le graphe complet de la base avec vis-network (bibliothèque locale).
   Les données viennent de la vue Django via {{ graphe|json_script }}. */
(function () {
    var brut = document.getElementById("donnees-graphe");
    if (!brut || typeof vis === "undefined") { return; }
    var donnees = JSON.parse(brut.textContent);

    // une couleur par type d'entité
    var COULEURS = {
        ville: "#4a7fb5", region: "#003366", pays: "#c0392b", produit: "#3e8e41",
        filiere: "#8e6bbf", marche: "#e0a526", organisation: "#16a085",
        institution: "#7f8c8d", enquete: "#d35400"
    };
    var couleur = function (t) { return COULEURS[t] || "#999999"; };

    var noeuds = new vis.DataSet(donnees.noeuds.map(function (n) {
        return {
            // PAS de `group` : vis-network lui applique sa propre palette automatique
            // (jaune, rose, violet...) qui écrase nos couleurs. On garde le type dans `type`.
            id: n.id, label: n.label, type: n.type, url: n.url,
            value: n.degre,                        // taille proportionnelle au degré
            title: n.label + " — " + n.type_libelle + " (degré " + n.degre + ")",
            color: { background: couleur(n.type), border: couleur(n.type),
                     highlight: { background: couleur(n.type), border: "#000000" },
                     hover: { background: couleur(n.type), border: "#000000" } },
            shapeProperties: { borderDashes: n.fictive ? [4, 3] : false },
            borderWidth: n.fictive ? 2 : 1,
            font: { size: 11 }
        };
    }));
    var aretes = new vis.DataSet(donnees.aretes.map(function (a, i) {
        return { id: i, from: a.from, to: a.to, title: a.relation.replace(/_/g, " "),
                 type: a.relation, arrows: "to", color: { color: "#bbbbbb", opacity: 0.6 },
                 width: 0.6 };
    }));

    var reseau = new vis.Network(document.getElementById("graphe"),
        { nodes: noeuds, edges: aretes },
        {
            nodes: { shape: "dot", scaling: { min: 5, max: 28 } },
            edges: { smooth: false, arrows: { to: { scaleFactor: 0.4 } } },
            physics: {
                solver: "barnesHut",
                barnesHut: { gravitationalConstant: -3000, springLength: 70, damping: 0.4 },
                stabilization: { iterations: 250 }
            },
            interaction: { hover: true, tooltipDelay: 150 }
        });
    // on fige la physique une fois le dessin stabilisé : le graphe ne bouge plus tout seul
    reseau.once("stabilizationIterationsDone", function () {
        reseau.setOptions({ physics: false });
        reseau.fit({ animation: false });   // cadre tout le graphe dans la fenêtre
    });

    // clic sur un sommet -> sa fiche
    reseau.on("click", function (p) {
        if (p.nodes.length) { window.location.href = noeuds.get(p.nodes[0]).url; }
    });

    // légende cliquable : afficher / masquer un type
    var types = {};
    donnees.noeuds.forEach(function (n) { types[n.type] = n.type_libelle; });
    var cachés = {};
    var legende = document.getElementById("legende");
    Object.keys(types).forEach(function (t) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "pastille";
        b.style.borderColor = couleur(t);
        b.innerHTML = '<i style="background:' + couleur(t) + '"></i>' + types[t];
        b.onclick = function () {
            cachés[t] = !cachés[t];
            b.classList.toggle("eteinte", cachés[t]);
            noeuds.update(donnees.noeuds.map(function (n) {
                return { id: n.id, hidden: !!cachés[n.type] };
            }));
        };
        legende.appendChild(b);
    });

    // recherche : sélectionne et centre le sommet dont le nom contient la saisie
    document.getElementById("cherche").addEventListener("input", function (e) {
        var q = e.target.value.trim().toLowerCase();
        if (!q) { reseau.unselectAll(); return; }
        var trouves = donnees.noeuds.filter(function (n) {
            return n.label.toLowerCase().indexOf(q) !== -1;
        }).map(function (n) { return n.id; });
        reseau.selectNodes(trouves);
        if (trouves.length) { reseau.focus(trouves[0], { scale: 1.1, animation: true }); }
    });

    // export en image : on agrandit temporairement le canevas (3000 x 2000), on recadre,
    // on copie le dessin sur un fond blanc avec un titre, puis on remet la taille normale.
    // vis-network applique la taille de façon asynchrone : on attend entre chaque étape.
    // cadrage calculé à la main : plus fiable que fit() juste après un changement de taille
    function cadrer(largeur, hauteur) {
        var pos = reseau.getPositions(), xs = [], ys = [];
        Object.keys(pos).forEach(function (id) {
            if (noeuds.get(parseInt(id, 10)) && !noeuds.get(parseInt(id, 10)).hidden) {
                xs.push(pos[id].x); ys.push(pos[id].y);
            }
        });
        if (!xs.length) { return; }
        var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs),
            y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
        var echelle = Math.min((largeur - 240) / Math.max(x1 - x0, 1), (hauteur - 240) / Math.max(y1 - y0, 1));
        reseau.moveTo({ position: { x: (x0 + x1) / 2, y: (y0 + y1) / 2 }, scale: echelle, animation: false });
    }
    var bouton = document.getElementById("graphe-png");
    if (bouton) {
        bouton.addEventListener("click", function () {
            var conteneur = document.getElementById("graphe");
            var hauteurAvant = conteneur.style.height;
            conteneur.style.width = "3000px";
            conteneur.style.height = "2000px";
            reseau.setSize("3000px", "2000px");
            setTimeout(function () {
                reseau.redraw();
                cadrer(3000, 2000);
                setTimeout(function () {
                    cadrer(3000, 2000);                 // 2e recadrage, sur la taille définitive
                    reseau.once("afterDrawing", function () {
                        var source = conteneur.querySelector("canvas");
                        var sortie = document.createElement("canvas");
                        sortie.width = source.width;
                        sortie.height = source.height + 90;
                        var c = sortie.getContext("2d");
                        c.fillStyle = "#ffffff";
                        c.fillRect(0, 0, sortie.width, sortie.height);
                        c.fillStyle = "#003366";
                        c.font = "bold 44px Arial";
                        c.fillText("Graphe de connaissances AACKG — " + donnees.noeuds.length +
                                   " entités, " + donnees.aretes.length + " faits", 40, 62);
                        c.drawImage(source, 0, 90);
                        sortie.toBlob(function (blob) {
                            GraphEco.telecharger(blob, "aackg_graphe_connaissances.png");
                            conteneur.style.width = "";
                            conteneur.style.height = hauteurAvant;
                            reseau.setSize("100%", "100%");
                            setTimeout(function () { reseau.redraw(); reseau.fit({ animation: false }); }, 400);
                        }, "image/png");
                    });
                    reseau.redraw();
                }, 500);
            }, 500);
        });
    }
})();
