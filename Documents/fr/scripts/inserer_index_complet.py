#!/usr/bin/env python3
r"""
============================================================
SCRIPT D'INSERTION D'INDEX — RAPPORT COMPLET
============================================================
Document cible : src/<DOC_NAME>.md          (via $DOC_NAME)
Sortie         : src/<DOC_NAME>_indexe.md
Makefile       : Makefile (cible `inserer`)
============================================================
DÉFENSES CONTRE « Something's wrong -- perhaps a missing \item » :
1. Aucun \glsadd dans les labels \item[...] / \bibitem[...]
2. Masque des environnements de listes brutes (pas d'insertion dedans)
3. Les lignes \item/\bibitem elles-mêmes sont ignorées
4. Les blocs de code ``` (dont ```{=latex}) ne sont jamais touchés
5. POST-TRAITEMENT : tous les environnements de listes brutes (description,
itemize...) écrits dans le Markdown sont encadrés par un bloc
```{=latex} complet — Pandoc les transmet alors tels quels quelle que
soit sa version, et xelatex ne voit plus d'items nus. Les \begin
orphelins sont réutilisés ou supprimés. Fichier source JAMAIS modifié.
6. NETTOYAGE FINAL : les fences ```{=latex} et ``` résiduels dans le .tex
sont supprimés (artefacts non consommés par Pandoc). Pandoc ne produit
jamais de fences dans sa sortie : tout fence résiduel est un artefact.
============================================================
"""
import re
import os
import unicodedata
import hashlib
import sys

# --- Nom du document : lu depuis l'environnement (exporté par le Makefile) ---
DOC_NAME = os.environ.get('DOC_NAME', 'doc_unique_fr_04-12')

# --- Configuration des chemins absolus ---
DOSSIER_SCRIPT = os.path.dirname(os.path.abspath(__file__))
DOSSIER_RACINE = os.path.dirname(DOSSIER_SCRIPT)

# Chemins par défaut — TOUS dérivés de DOC_NAME
DEFAUT_SOURCE = os.path.join(DOSSIER_RACINE, f'src/{DOC_NAME}.md')
DEFAUT_INDEXE = os.path.join(DOSSIER_RACINE, f'src/{DOC_NAME}_indexe.md')

# Priorité aux arguments de la ligne de commande
if len(sys.argv) >= 3:
    FICHIER_SOURCE = sys.argv[1]
    FICHIER_INDEXE = sys.argv[2]
else:
    FICHIER_SOURCE = DEFAUT_SOURCE
    FICHIER_INDEXE = DEFAUT_INDEXE
    print(f"INFO : chemins par défaut (DOC_NAME={DOC_NAME})")
    print(f"       Source : {FICHIER_SOURCE}")
    print(f"       Sortie : {FICHIER_INDEXE}")

FICHIERS_BIB_INDEX = [
    os.path.join(DOSSIER_RACINE, 'bib/notations.bib'),
    os.path.join(DOSSIER_RACINE, 'bib/glossaire_fr.bib'),
    os.path.join(DOSSIER_RACINE, 'bib/mots_cles.bib'),
]

FICHIER_BIB_BIBLIO      = os.path.join(DOSSIER_RACINE, 'bib/biblio-unique.bib')
FICHIER_MOTS_CLES_BIB   = os.path.join(DOSSIER_RACINE, 'bib/mots_cles.bib')
FICHIER_LOG_NON_TROUVES = os.path.join(DOSSIER_RACINE, f'termes_non_trouves_{DOC_NAME}.txt')

ENV_TABLEAU = r'(tabular|tabularx|xltabular|longtable|array|sidewaystable|table)'

# Environnements de listes LaTeX brutes : aucune insertion de \glsadd dedans.
# Un \glsadd dans le label \item[...] d'une liste brute casse la structure
# (« Something's wrong -- perhaps a missing \item ») et pollue le lexique.
ENV_LISTE = r'(description|itemize|enumerate|trivlist)'

TERMES_EXCLUS = {'gap', 'gap-spectral', 'gap_spectral'}

# --- Post-traitement : réparation des items orphelins ---------------------
ITEM_LIGNE_RE   = re.compile(r'^\s*\\item\b')
ITEM_LIBELLE_RE = re.compile(r'^\s*\\item\s*\[')

# Lignes qui terminent une série d'items orphelins : tout début/fin
# d'environnement, structure Markdown (#, |) ou ouverture de fence.
STOP_RUN_RE = re.compile(r'^\s*(\\(begin|end)\b|[#|]|```)')


def creer_cle_valide(mot):
    cle = mot.strip().lower()
    cle = unicodedata.normalize('NFKD', cle).encode('ascii', 'ignore').decode('ascii')
    cle = re.sub(r'[^a-z0-9]+', '_', cle)
    cle = cle.strip('_')
    if not cle:
        cle = "mot_c_" + hashlib.md5(mot.encode('utf-8')).hexdigest()[:8]
    return cle


def extraire_nom_avec_accolades(bloc):
    """Extrait le contenu de name = {...} en gérant les accolades imbriquées."""
    match = re.search(r'name\s*=\s*\{', bloc)
    if not match:
        return None
    debut = match.end()
    profondeur = 1
    i = debut
    while i < len(bloc) and profondeur > 0:
        if bloc[i] == '{':
            profondeur += 1
        elif bloc[i] == '}':
            profondeur -= 1
        i += 1
    if profondeur == 0:
        return bloc[debut:i-1].strip()
    return None


def extraire_termes_index(fichiers_bib):
    """Extrait les termes des fichiers .bib - compatible @entry et @misc"""
    termes = {}
    for fichier in fichiers_bib:
        if not os.path.exists(fichier):
            continue
        with open(fichier, 'r', encoding='utf-8') as f:
            contenu = f.read()
        entries = re.finditer(r'@\w+\{([^,\s]+)\s*,(.*?)(?=@|\Z)', contenu, re.DOTALL)
        for match in entries:
            cle = match.group(1).strip()
            bloc = match.group(2)
            nom = extraire_nom_avec_accolades(bloc)
            if nom is None:
                nom = cle
            parts = re.split(r'\s*\(([^)]+)\)\s*', nom)
            for part in parts:
                part = part.strip()
                if not part:
                    continue
                nom_normalise = unicodedata.normalize('NFKD', part.lower()).encode('ascii', 'ignore').decode('ascii')
                nom_normalise = re.sub(r'\s+', ' ', nom_normalise).strip()
                if nom_normalise not in termes:
                    termes[nom_normalise] = (part, cle)
    return list(termes.values())


def extraire_mots_cles_biblio(fichier_bib):
    mots_cles = set()
    if not os.path.exists(fichier_bib):
        return []
    with open(fichier_bib, 'r', encoding='utf-8') as f:
        matches = re.findall(r'keywords\s*=\s*\{([^}]+)\}', f.read(), re.IGNORECASE)
    for kw_block in matches:
        for mot in kw_block.split(','):
            mot = mot.strip()
            if mot:
                mots_cles.add(mot)
    return list(mots_cles)


def generer_bib_mots_cles(mots_cles, fichier_sortie):
    os.makedirs(os.path.dirname(fichier_sortie), exist_ok=True)
    with open(fichier_sortie, 'w', encoding='utf-8') as f:
        f.write("% Fichier généré automatiquement par inserer_index.py\n")
        for mot in mots_cles:
            cle = creer_cle_valide(mot)
            nom_echappe = mot.replace('_', '\\_')
            f.write(f"@entry{{{cle},\n")
            f.write(f"  name = {{{nom_echappe}}},\n")
            f.write(f"  description = {{}}\n")
            f.write(f"}}\n")
    print(f"✅ Fichier d'index généré : {fichier_sortie} ({len(mots_cles)} mots-clés)")


# ---------------------------------------------------------------------------
# Protections
# ---------------------------------------------------------------------------
def proteger_glsadd_existants(texte):
    """Remplace temporairement chaque \\glsadd{...} par un placeholder \\x00N\\x00."""
    blocs = []
    def _sub(m):
        blocs.append(m.group(0))
        return f"\x00{len(blocs) - 1}\x00"
    texte_protege = re.sub(r"\\glsadd\{[^{}]*\}", _sub, texte)
    return texte_protege, blocs


def restaurer_glsadd(texte, blocs):
    def _sub(m):
        idx = int(m.group(1))
        return blocs[idx] if 0 <= idx < len(blocs) else m.group(0)
    return re.sub(r"\x00(\d+)\x00", _sub, texte)


def masquer_math(texte):
    return re.sub(r"\$[^$]*\$", lambda m: " " * len(m.group(0)), texte)


def masquer_latex(texte):
    """Masque les commandes LaTeX avec accolades pour éviter d'insérer
    des \\glsadd à l'intérieur.
    Masque AUSSI les labels \\item[...] / \\bibitem[...] : aucun \\glsadd
    ne doit être inséré dans l'argument optionnel d'un \\item."""
    texte = re.sub(
        r'\\(?:item|bibitem)\s*\[[^\]]*\]',
        lambda m: " " * len(m.group(0)),
        texte
    )
    return re.sub(
        r'\\(?:text|mathrm|mathbf|mathit|mathcal|mathbb|operatorname|gls|glspl|Gls|Glspl|emph|textbf|textit)\{[^{}]*\}',
        lambda m: " " * len(m.group(0)),
        texte
    )


# ---------------------------------------------------------------------------
# CORRECTIF 3 : détection des runs contenant des tableaux Markdown
# ---------------------------------------------------------------------------
def run_contient_tableau(lignes, debut, fin):
    """Vrai si le run contient une ligne de tableau Markdown ou un
    environnement tabulaire LaTeX. Dans ce cas, ne PAS encadrer :
    Pandoc ne parserait plus le tableau et recracherait le fence."""
    for k in range(debut, fin + 1):
        l = lignes[k]
        if re.match(r'^\s*\|', l):
            return True
        if re.search(r'\\begin\{(tabular|longtable|xltabular|array)', l):
            return True
    return False


# ---------------------------------------------------------------------------
# CORRECTIF 1 : nettoyage des fences résiduels dans le .tex
# ---------------------------------------------------------------------------
def supprimer_fences_litteraux(texte):
    r"""Supprime les fences Markdown résiduels dans le .tex généré.

    Pandoc, en mode raw_tex, convertit un fence ```{=latex} en son contenu
    LaTeX SANS laisser le fence dans la sortie. Donc dans le .tex final,
    tout fence ```{=latex} ou ``` résiduel est FORCÉMENT un artefact
    (fence non consommé à cause d'un contexte non parsé : indentation,
    tableau, paragraphe collé, imbrication, etc.).

    Les supprimer ne casse rien : le contenu LaTeX autour reste intact.
    """
    lignes = texte.split('\n')
    sorties = []
    for l in lignes:
        if re.match(r'^\s*`{3,4}\{=latex\}\s*$', l):
            continue
        if re.match(r'^\s*`{3,4}\s*$', l):
            continue
        sorties.append(l)
    return '\n'.join(sorties)


# ---------------------------------------------------------------------------
# Post-traitement : encapsulation des items LaTeX orphelins
# ---------------------------------------------------------------------------
def reparer_items_orphelins(texte):
    r"""Encadre les environnements de listes LaTeX du Markdown par des blocs
    ```{=latex} ...``` et encapsule les séries de \item orphelins.
    Pourquoi : un \item[...] exécuté hors d'une liste fait échouer xelatex
    (« Something's wrong -- perhaps a missing \item »). Cela arrive quand le
    glossaire du Markdown contient des \item nus, un \begin{description} sans
    \end (Pandoc échappe alors le \begin en texte et laisse les items nus),
    ou avec certains Pandoc anciens quand des lignes vides séparent les items.
    Règles :
    - les blocs de code ``` (dont ```{=latex}) sont opaques -> idempotent ;
    - tout environnement apparié sur lignes dédiées est encadré par un
      fence {=latex} : équivalent au passage brut de Pandoc, mais insensible
      aux lignes vides et à la version de Pandoc ;
    - les séries d'items orphelins sont encapsulées dans \begin{env}...
      \end{env} ; un \begin{...}[options] orphelin juste au-dessus est
      réutilisé comme ouverture (options enumitem préservées) ;
    - env choisi : description si les items sont libellés (\item[x]),
      itemize sinon ;
    - une ligne vide termine la série SAUF si un autre \item suit.
    Retourne (texte_réparé, rapport).
    """
    lignes = texte.split('\n')
    n = len(lignes)
    
    # Regex améliorée pour gérer les options avec accolades imbriquées
    # Ex: \begin{description}[leftmargin=2.2cm, style=nextline, font=\bfseries]
    BEGIN_DEDIE_RE = re.compile(r'^\s*\\begin\{(\w+)\}(?:\[(?:[^\[\]]|\{[^{}]*\})*\])?\s*$')
    END_DEDIE_RE = re.compile(r'^\s*\\end\{(\w+)\}\s*$')
    
    # 1) Fence de code : TOUTES les lignes entre ``` et ``` sont opaques
    hors_code = [True] * n
    i = 0
    while i < n:
        if lignes[i].strip().startswith('```'):
            j = i + 1
            while j < n and not lignes[j].strip().startswith('```'):
                j += 1
            if j < n:
                for k in range(i, j + 1):
                    hors_code[k] = False
                i = j + 1
            else:
                for k in range(i, n):
                    hors_code[k] = False
                i = n
        else:
            i += 1
    
    # 2) Appariement de TOUS les environnements de listes (hors code)
    pile = {}
    intervalles = []          # (debut, fin) des environnements appariés
    orphelins = []            # (indice, 'begin'|'end', env)
    
    for i, ligne in enumerate(lignes):
        if not hors_code[i]:
            continue
        m_deb = re.search(r'\\begin\{(' + ENV_LISTE + r')\}(?:\[(?:[^\[\]]|\{[^{}]*\})*\])?', ligne)
        m_fin = re.search(r'\\end\{(' + ENV_LISTE + r')\}', ligne)
        if m_deb:
            pile.setdefault(m_deb.group(1), []).append(i)
        if m_fin:
            env = m_fin.group(1)
            if pile.get(env):
                intervalles.append((pile[env].pop(), i))
            else:
                orphelins.append((i, 'end', env))
    
    for env, p in pile.items():
        for i in p:
            orphelins.append((i, 'begin', env))
    
    proteges = set()
    for debut, fin in intervalles:
        proteges.update(range(debut, fin + 1))
    
    # \begin/\end orphelins sur lignes dédiées : supprimés ou réutilisés
    a_supprimer = set()
    for i, type_ev, env in orphelins:
        m = (BEGIN_DEDIE_RE if type_ev == 'begin' else END_DEDIE_RE).match(lignes[i])
        if m and m.group(1) == env:
            a_supprimer.add(i)
    
    # 3) Environnements appariés à encadrer (niveau supérieur uniquement,
    #    begin sur ligne dédiée — argument optionnel enumitem autorisé)
    #    CORRECTIF 3 : ne pas encadrer si le run contient un tableau Markdown.
    a_encadrer = []
    for debut, fin in sorted(intervalles, key=lambda t: (t[0], t[1])):
        if any(debut > d and fin < f for d, f in a_encadrer):
            continue                      # imbriqué : le parent sera encadré
        if any(debut < f and fin > d for d, f in a_encadrer):
            continue                      # chevauchement anormal : ne pas toucher
        m = BEGIN_DEDIE_RE.match(lignes[debut])
        if m and m.group(1) in ('description', 'itemize', 'enumerate', 'trivlist'):
            if not run_contient_tableau(lignes, debut, fin):
                a_encadrer.append((debut, fin))
    
    # 4) Séries d'items orphelins
    begin_orphelin = {i: env for i, t_ev, env in orphelins
                      if t_ev == 'begin' and i in a_supprimer}
    
    def est_item(i):
        return (hors_code[i] and i not in proteges and i not in a_supprimer
                and bool(ITEM_LIGNE_RE.match(lignes[i])))
    
    def est_stop(i):
        return ((not hors_code[i]) or i in proteges or i in a_supprimer
                or bool(STOP_RUN_RE.match(lignes[i])))
    
    runs = []                   # (debut, fin, env, opener)
    openers_consommes = set()
    i = 0
    while i < n:
        if not est_item(i):
            i += 1
            continue
        debut_run = i
        env = 'description' if ITEM_LIBELLE_RE.match(lignes[i]) else 'itemize'
        opener = '\\begin{' + env + '}'
        
        # Réutiliser un \begin orphelin dédié juste au-dessus (avec [options])
        j = debut_run - 1
        while j >= 0 and hors_code[j] and not lignes[j].strip():
            j -= 1
        if j >= 0 and hors_code[j] and j in begin_orphelin:
            opener = lignes[j]
            env = begin_orphelin[j]
            a_supprimer.add(j)
            openers_consommes.add(j)
            for k in range(j + 1, debut_run):
                a_supprimer.add(k)          # lignes vides absorbées
        
        i += 1
        while i < n:
            if est_item(i):
                i += 1
                continue
            if not lignes[i].strip():
                # lignes vides incluses seulement si un autre item suit
                k = i
                while k < n and not lignes[k].strip():
                    k += 1
                if k < n and est_item(k) and not est_stop(k):
                    i = k
                    continue
                break
            if est_stop(i):
                break
            i += 1              # ligne de définition : incluse dans le bloc
        # CORRECTIF 3 : ne pas encadrer un run contenant un tableau
        if not run_contient_tableau(lignes, debut_run, i - 1):
            runs.append((debut_run, i - 1, env, opener))
    
    if not runs and not a_supprimer and not a_encadrer:
        return texte, {'blocs': 0, 'items': 0, 'begins': 0, 'ends': 0,
                       'encadres': 0, 'envs': {}}
    
    # 5) Assemblage : suppressions + encadrements + encapsulations
    fin_run_par_debut = {d: (f, env, op) for d, f, env, op in runs}
    encadrer_debuts = {d: f for d, f in a_encadrer}
    sorties = []
    nb_items = 0
    nb_encadres = 0
    i = 0
    while i < n:
        if i in a_supprimer:
            i += 1
            continue
        if i in fin_run_par_debut:
            fin, env, opener = fin_run_par_debut[i]
            # CORRECTIF 2 : ligne vide inconditionnelle avant le fence
            if sorties:
                sorties.append('')
            sorties.append('```{=latex}')
            sorties.append(opener)
            for j2 in range(i, fin + 1):
                sorties.append(lignes[j2])
                if ITEM_LIGNE_RE.match(lignes[j2]):
                    nb_items += 1
            sorties.append('\\end{' + env + '}')
            sorties.append('```')
            # CORRECTIF 2 : ligne vide inconditionnelle après le fence
            sorties.append('')
            i = fin + 1
            continue
        if i in encadrer_debuts:
            fin = encadrer_debuts[i]
            # CORRECTIF 2 : ligne vide inconditionnelle avant le fence
            if sorties:
                sorties.append('')
            sorties.append('```{=latex}')
            nb_encadres += 1
            for j2 in range(i, fin + 1):
                sorties.append(lignes[j2])
            sorties.append('```')
            # CORRECTIF 2 : ligne vide inconditionnelle après le fence
            sorties.append('')
            i = fin + 1
            continue
        sorties.append(lignes[i])
        i += 1
    
    rapport = {
        'blocs': len(runs),
        'items': nb_items,
        'begins': sum(1 for i2 in a_supprimer
                      if re.match(r'^\s*\\begin\{', lignes[i2])
                      and i2 not in openers_consommes),
        'ends': sum(1 for i2 in a_supprimer
                    if re.match(r'^\s*\\end\{', lignes[i2])),
        'encadres': nb_encadres,
        'envs': {},
    }
    for _, _, env, _ in runs:
        rapport['envs'][env] = rapport['envs'].get(env, 0) + 1
    
    return '\n'.join(sorties), rapport


def corriger_imbrications(lignes):
    pattern = re.compile(r"\\glsadd\{([^{}]*)\\glsadd\{([^{}]*)\}([^{}]*)\}")
    corrections = 0
    for i in range(len(lignes)):
        while True:
            m = pattern.search(lignes[i])
            if not m:
                break
            avant, cle_interne, apres = m.group(1), m.group(2), m.group(3)
            remplacement = f"\\glsadd{{{cle_interne}}}\\glsadd{{{avant}{apres}}}"
            lignes[i] = lignes[i][:m.start()] + remplacement + lignes[i][m.end():]
            corrections += 1
    return corrections


# ---------------------------------------------------------------------------
# Insertion (version accélérée : boucle lignes → termes + pré-filtre substring)
# ---------------------------------------------------------------------------
def inserer_dans_texte(fichier_entree, fichier_sortie, termes):
    if not os.path.exists(fichier_entree):
        print(f"⚠️  Fichier non trouvé : {fichier_entree}")
        return
    
    with open(fichier_entree, 'r', encoding='utf-8') as f:
        lignes = f.readlines()
    
    # Protection YAML
    yaml_header = ""
    if lignes and lignes[0].strip() == '---':
        idx = 0
        yaml_header += lignes[0]
        for i in range(1, len(lignes)):
            yaml_header += lignes[i]
            if lignes[i].strip() == '---':
                idx = i + 1
                break
        lignes = lignes[idx:]
    
    lignes_originales = list(lignes)
    
    # Masque tableau
    masque_tableau = [False] * len(lignes)
    dans_tableau = False
    for i, ligne in enumerate(lignes):
        if re.search(r'\\begin\{' + ENV_TABLEAU + r'\}', ligne):
            dans_tableau = True
        if re.search(r'\\end\{' + ENV_TABLEAU + r'\}', ligne):
            dans_tableau = False
        masque_tableau[i] = dans_tableau
    
    # Masque code (```...```)
    masque_code = [False] * len(lignes)
    dans_code = False
    for i, ligne in enumerate(lignes):
        if ligne.strip().startswith('```'):
            dans_code = not dans_code
        masque_code[i] = dans_code
    
    # Masque listes LaTeX brutes (description/itemize/enumerate/trivlist)
    # écrites en raw_tex dans le Markdown : Pandoc les passe telles quelles,
    # et un \glsadd dans un label \item[...] y est interdit.
    masque_liste = [False] * len(lignes)
    dans_liste = False
    for i, ligne in enumerate(lignes):
        if re.search(r'\\begin\{(' + ENV_LISTE + r')\}(?:\[(?:[^\[\]]|\{[^{}]*\})*\])?', ligne):
            dans_liste = True
        if re.search(r'\\end\{(' + ENV_LISTE + r')\}', ligne):
            dans_liste = False
        masque_liste[i] = dans_liste
    
    nb_items_proteges = 0
    
    # Préparation des termes (patterns + pré-filtres)
    termes_prepares = []
    for mot_cherche, cle_inserer in termes:
        if cle_inserer in TERMES_EXCLUS or mot_cherche.lower() in TERMES_EXCLUS:
            continue
        is_cjk = bool(re.search(r'[\u4e00-\u9fff]', mot_cherche))
        if not is_cjk and len(mot_cherche) < 3:
            continue
        if is_cjk and len(mot_cherche) < 2:
            continue
        
        mot_a_chercher = mot_cherche.replace('!', ' ')
        cle_a_inserer = cle_inserer
        variantes = [mot_a_chercher]
        if mot_a_chercher.endswith('al'):
            variantes.append(mot_a_chercher[:-2] + 'aux')
        if mot_a_chercher.endswith('el'):
            variantes.append(mot_a_chercher[:-2] + 'elle')
        if mot_a_chercher.endswith('et'):
            variantes.append(mot_a_chercher + 'te')
        if mot_a_chercher.endswith('er'):
            variantes.append(mot_a_chercher[:-2] + 'ère')
        if mot_a_chercher.endswith('eux'):
            variantes.append(mot_a_chercher[:-3] + 'euse')
        if mot_a_chercher.endswith('f'):
            variantes.append(mot_a_chercher[:-1] + 've')
        
        alternatives_echappees = []
        for v in variantes:
            v_echappe = re.escape(v)
            v_echappe = v_echappe.replace(r'\ ', r'\s+')
            alternatives_echappees.append(v_echappe)
        alternatives = '|'.join(alternatives_echappees)
        
        pattern = re.compile(
            r'(?<![a-zA-Z0-9_])'
            r'(?<!\\glsadd\{)(?<!\\index\{)(?<!\\ref\{)(?<!\\label\{)'
            r'(?<!\\text\{)(?<!\\mathrm\{)(?<!\\mathbf\{)(?<!\\mathit\{)'
            r'(?<!\\mathcal\{)(?<!\\mathbb\{)(?<!\\operatorname\{)'
            r'(' + alternatives + r')'
            r'(?:e|elle|es|s)?'
            r'(?![a-zA-Z0-9_])'
            r'(?!\s*\\protect\\glsadd|\s*\\glsadd)',
            re.IGNORECASE
        )
        mot_lower = mot_a_chercher.lower()
        termes_prepares.append((pattern, cle_a_inserer, mot_lower, mot_cherche))
    
    trouve_par_terme = {t[3]: False for t in termes_prepares}
    
    # Boucle LIGNES en premier
    for i, ligne in enumerate(lignes):
        if masque_tableau[i] or masque_code[i] or masque_liste[i]:
            continue
        
        est_titre = (
            bool(re.match(r'^\s*#+\s', ligne)) or
            bool(re.match(
                r'^\s*\\(part|chapter|section|subsection|subsubsection|paragraph|subparagraph)\*?\{',
                ligne
            ))
        )
        if est_titre:
            continue
        if re.match(r'^\s*#+\s*[\d\.]+\s*$', ligne):
            continue
        if re.match(r'^\s*%', ligne):
            continue
        if re.match(r'^\s*\\(small|footnotesize|scriptsize|setlength|renewcommand|arraystretch)', ligne):
            continue
        if re.match(r'^\s*\\(section|subsection|subsubsection|chapter|part|begin|end|maketitle|tableofcontents|appendix|label|centering)', ligne):
            continue
        
        # Lignes d'items LaTeX bruts : jamais de \\glsadd dans (ou après) \\item[...]
        if re.match(r'^\s*\\(item|bibitem)\b', ligne):
            nb_items_proteges += 1
            continue
        
        if any(ext in ligne for ext in ['.py', '.csv', '.png', '.jpg', '.pdf', '.tex', '.bib']):
            continue
        if re.match(r'^\s*[\$\|=&]', ligne.strip()):
            continue
        if ligne.strip().startswith('[') or ligne.strip().startswith(']'):
            continue
        
        ligne_protegee, blocs_glsadd = proteger_glsadd_existants(ligne)
        ligne_sans_citations = re.sub(r'\[@[^\]]+\]', lambda m: ' ' * len(m.group(0)), ligne_protegee)
        ligne_sans_citations = re.sub(r'@\w+', lambda m: ' ' * len(m.group(0)), ligne_sans_citations)
        ligne_sans_citations = re.sub(r'\\cite\{[^}]+\}', lambda m: ' ' * len(m.group(0)), ligne_sans_citations)
        ligne_recherche = masquer_latex(masquer_math(ligne_sans_citations))
        ligne_recherche_lower = ligne_recherche.lower()
        ligne_protegee_lower = ligne_protegee.lower()
        
        nouvelle_ligne_p = ligne_protegee
        modifiee = False
        
        # Phase 1a : insertions termes NORMAUX
        insertions = []
        suffixe = '\\protect\\glsadd' if est_titre else '\\glsadd'
        for pattern, cle_a_inserer, mot_lower, mot_origine in termes_prepares:
            if '$' in mot_origine:
                continue
            if mot_lower not in ligne_recherche_lower:
                continue
            for m in pattern.finditer(ligne_recherche):
                insertions.append((m.end(), f'{suffixe}{{{cle_a_inserer}}}', mot_origine))
        
        # Phase 1b : appliquer (droite → gauche)
        if insertions:
            for pos, ins, mot_origine in sorted(insertions, key=lambda x: x[0], reverse=True):
                nouvelle_ligne_p = nouvelle_ligne_p[:pos] + ins + nouvelle_ligne_p[pos:]
                trouve_par_terme[mot_origine] = True
                modifiee = True
        
        # Phase 2 : termes LaTeX
        for pattern, cle_a_inserer, mot_lower, mot_origine in termes_prepares:
            if '$' not in mot_origine:
                continue
            if mot_lower not in ligne_protegee_lower:
                continue
            if mot_origine.count('$') % 2 != 0:
                continue
            avant = nouvelle_ligne_p.count(f'\\glsadd{{{cle_a_inserer}}}')
            def repl_latex(m, _cle=cle_a_inserer, _suf=suffixe):
                return m.group(0) + f'{_suf}{{{_cle}}}'
            nouvelle_ligne_p = pattern.sub(repl_latex, nouvelle_ligne_p)
            count = nouvelle_ligne_p.count(f'\\glsadd{{{cle_a_inserer}}}') - avant
            if count > 0:
                modifiee = True
                trouve_par_terme[mot_origine] = True
        
        if modifiee:
            lignes[i] = restaurer_glsadd(nouvelle_ligne_p, blocs_glsadd)
    
    termes_non_trouves = [t for t, found in trouve_par_terme.items() if not found]
    print(f"\n📊 Diagnostic des {len(termes_non_trouves)} termes non trouvés...")
    
    if termes_non_trouves:
        motifs = [re.escape(t.replace('!', ' ')) for t in termes_non_trouves]
        motif_global = re.compile('(' + '|'.join(motifs) + ')', re.IGNORECASE)
        diagnostic = {t: [] for t in termes_non_trouves}
        
        for i, ligne in enumerate(lignes_originales):
            if masque_tableau[i]:
                categorie = "TABLEAU"
            elif masque_liste[i]:
                categorie = "LISTE LATEX"
            elif masque_code[i]:
                categorie = "CODE"
            elif re.match(r'^\s*\\', ligne):
                categorie = "COMMANDE LATEX"
            elif re.match(r'^\s*%', ligne):
                categorie = "COMMENTAIRE"
            elif '\\cite{' in ligne or re.search(r'@\w+', ligne):
                categorie = "CITATION"
            elif '$' in ligne:
                categorie = "FORMULE"
            elif ligne.strip().startswith('[') or ligne.strip().startswith(']'):
                categorie = "RÉFÉRENCE"
            elif any(ext in ligne for ext in ['.py', '.csv', '.png', '.jpg', '.pdf', '.tex', '.bib']):
                categorie = "FICHIER"
            else:
                categorie = "TEXTE NARRATIF"
            
            for match in motif_global.finditer(ligne):
                terme_trouve = match.group(1)
                for t in termes_non_trouves:
                    if t.replace('!', ' ').lower() == terme_trouve.lower():
                        diagnostic[t].append(f"ligne {i+1} ({categorie})")
                        break
        
        with open(FICHIER_LOG_NON_TROUVES, 'w', encoding='utf-8') as f:
            f.write("# Diagnostic des termes non trouvés\n")
            f.write("# Format : terme : ligne N (catégorie), ligne M (catégorie), ...\n")
            for terme in termes_non_trouves:
                occurrences = diagnostic[terme]
                if occurrences:
                    f.write(f"{terme} : {', '.join(occurrences)}\n")
                else:
                    f.write(f"{terme} : ABSENT DU TEXTE\n")
    else:
        with open(FICHIER_LOG_NON_TROUVES, 'w', encoding='utf-8') as f:
            f.write("# Aucun terme non trouvé.\n")
    
    print(f"📝 Termes non trouvés : {len(termes_non_trouves)} (voir {FICHIER_LOG_NON_TROUVES})")
    
    if nb_items_proteges:
        print(f"\nINFO : {nb_items_proteges} lignes \\item/bibitem LaTeX brut protégées "
              f"(aucun \\glsadd inséré dans les labels \\item[...]).")
    
    texte_final = yaml_header + "".join(lignes)
    
    # Défense n°5 : encapsulation des items orphelins (fichier source intact)
    texte_final, rap = reparer_items_orphelins(texte_final)
    
    if rap['blocs'] or rap['begins'] or rap['ends'] or rap['encadres']:
        print("\n=== 4. Réparation des items LaTeX orphelins ===")
        if rap['encadres']:
            print(f"   {rap['encadres']} environnement(s) apparié(s) encadré(s) "
                  f"par des fences ```{{=latex}}")
        for env, nb in sorted(rap['envs'].items()):
            print(f"   {rap['items']} item(s) orphelin(s) encapsulé(s) dans "
                  f"{nb} bloc(s) ```{{=latex}} \\begin{{{env}}}...\\end{{{env}}}")
        if rap['begins']:
            print(f"   {rap['begins']} ligne(s) \\begin{{...}} orpheline(s) supprimée(s)")
        if rap['ends']:
            print(f"   {rap['ends']} ligne(s) \\end{{...}} orpheline(s) supprimée(s)")
        print("   (le fichier source n'est pas modifié ; réparation réversible "
              "en régénérant)")
    
    # CORRECTIF 1 : nettoyage des fences résiduels dans le .tex
    nb_fences_avant = texte_final.count('```{=latex}') + texte_final.count('\n```\n')
    texte_final = supprimer_fences_litteraux(texte_final)
    nb_fences_apres = texte_final.count('```{=latex}') + texte_final.count('\n```\n')
    if nb_fences_avant > nb_fences_apres:
        print(f"\n=== 5. Nettoyage des fences résiduels ===")
        print(f"   {nb_fences_avant - nb_fences_apres} fence(s) ```{{=latex}} "
              f"supprimé(s) du .tex (artefacts non consommés par Pandoc)")
    
    with open(fichier_sortie, 'w', encoding='utf-8') as f:
        f.write(texte_final)
    
    print(f"\n✅ Fichier indexé généré : {fichier_sortie}")


def main():
    print("=== 1. Génération de mots_cles.bib ===")
    print("⚠️  Génération automatique DÉSACTIVÉE.")
    print("   Le fichier bib/mots_cles.bib est maintenant manuel.")
    print("   Éditez-le directement pour ajouter/retirer des termes.\n")
    
    if not os.path.exists(FICHIER_MOTS_CLES_BIB):
        print(f"⚠️  Fichier non trouvé : {FICHIER_MOTS_CLES_BIB}")
        print("   Créez-le manuellement avec les termes utiles.")
    
    print("=== 2. Extraction des termes d'index (dédupliqués) ===")
    termes_index = extraire_termes_index(FICHIERS_BIB_INDEX)
    print(f"Trouvé {len(termes_index)} termes d'index (après déduplication).\n")
    
    print("=== 3. Insertion automatique des \\glsadd{} ===")
    termes_index = sorted(termes_index, key=lambda x: len(x[0]), reverse=True)
    inserer_dans_texte(FICHIER_SOURCE, FICHIER_INDEXE, termes_index)


if __name__ == '__main__':
    main()