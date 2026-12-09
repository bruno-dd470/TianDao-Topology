# ============================================================
# MAKEFILE — Markdown → LaTeX → PDF (bib2gls + biber)
# ============================================================
# ⚠️  POUR CHANGER DE DOCUMENT, NE MODIFIER QUE LA LIGNE SUIVANTE :
DOC_NAME    := doc_unique_en_08-12
# ============================================================
SHELL       := /bin/bash
PANDOC      := pandoc
PDFLATEX    := xelatex
BIB2GLS     := bib2gls
BIBER       := biber
PYTHON      := python3

# Export pour que le script Python récupère le nom du document
export DOC_NAME

SRC_DIR     := src
BIB_DIR     := bib
SCRIPTS_DIR := scripts
BUILD_DIR   := build
OUT_DIR     := out
IMG_DIR     := images

# ============================================================
# TOUS LES NOMS DE FICHIERS DÉCOULENT DE DOC_NAME
# ============================================================
MAIN_MD      := $(SRC_DIR)/$(DOC_NAME)_indexe.md
MD_SOURCE    := $(SRC_DIR)/$(DOC_NAME).md
TEMPLATE     := template_en.tex
MAIN_TEX     := $(BUILD_DIR)/$(DOC_NAME).tex
MAIN_PDF     := $(OUT_DIR)/$(DOC_NAME).pdf
MAIN_AUX     := $(BUILD_DIR)/$(DOC_NAME).aux
MAIN_BCF     := $(BUILD_DIR)/$(DOC_NAME).bcf
MAIN_BBL     := $(BUILD_DIR)/$(DOC_NAME).bbl
MAIN_GLS     := $(BUILD_DIR)/$(DOC_NAME).gls

BIB_BIBLIO := $(BIB_DIR)/biblio-unique-en.bib
BIB_INDEX  := $(BIB_DIR)/notations.bib $(BIB_DIR)/glossaire_en.bib \
              $(BIB_DIR)/mots_cles_en.bib
BIB_ALL    := $(BIB_BIBLIO) $(BIB_INDEX)

PANDOC_OPTS := -f markdown+raw_tex+pipe_tables+footnotes+tex_math_dollars+tex_math_single_backslash+raw_attribute \
               --shift-heading-level-by=-1 \
               -t latex \
               --standalone \
               --toc \
               --toc-depth=4 \
               --template=$(TEMPLATE) \
               --biblatex \
               --bibliography=$(BIB_BIBLIO) \
               --variable=lang:en \
               --variable=colorlinks:true \
               --variable=linkcolor:blue \
               --variable=urlcolor:blue \
               --variable=toc-title:"Contents" \
               --resource-path=$(SRC_DIR):$(IMG_DIR):. \
               --variable=biblatexoptions:"backend=biber,style=authoryear,sorting=nyt"

PDFLATEX_OPTS := -interaction=nonstopmode -halt-on-error -output-directory=$(BUILD_DIR) -shell-escape
BIB2GLS_OPTS  := -d $(BUILD_DIR) --tex-encoding utf8 --group
BIBER_OPTS    := --input-directory=$(BUILD_DIR)

.PHONY: all pdf inserer index analyse manquants test clean clean_index cleanall help

all: pdf
pdf: $(MAIN_PDF)

inserer:
	@echo "============================================================"
	@echo "  Insertion automatique des \\glsadd{}"
	@echo "  Document : $(DOC_NAME)"
	@echo "============================================================"
	$(PYTHON) $(SCRIPTS_DIR)/inserer_index_complet.py

# Régénère automatiquement le Markdown indexé si la source, le script ou les .bib changent
$(MAIN_MD): $(MD_SOURCE) $(SCRIPTS_DIR)/inserer_index_complet.py $(BIB_INDEX)
	$(PYTHON) $(SCRIPTS_DIR)/inserer_index_complet.py

$(MAIN_TEX): $(MAIN_MD) $(TEMPLATE) $(BIB_ALL)
	@echo "============================================================"
	@echo "  Conversion Markdown → LaTeX"
	@echo "============================================================"
	@mkdir -p $(BUILD_DIR)
	$(PANDOC) $(PANDOC_OPTS) -o $(MAIN_TEX) $(MAIN_MD)
	@echo "✅ LaTeX généré : $(MAIN_TEX)"

$(MAIN_AUX): $(MAIN_TEX)
	@echo "============================================================"
	@echo "  Étape 1/4 : Première compilation LaTeX"
	@echo "============================================================"
	$(PDFLATEX) $(PDFLATEX_OPTS) $(MAIN_TEX)
	@echo "✅ .aux / .bcf générés (dans $(BUILD_DIR)/)"

$(MAIN_BBL): $(MAIN_AUX)
	@echo "============================================================"
	@echo "  Étape 2/4 : Bibliographie (biber)"
	@echo "============================================================"
	@if [ -f $(MAIN_BCF) ]; then \
		$(BIBER) $(BIBER_OPTS) $(DOC_NAME); \
		echo "✅ Bibliographie générée"; \
	else \
		echo "⚠️ Fichier .bcf non trouvé"; \
	fi

$(MAIN_GLS): $(MAIN_AUX) $(BIB_INDEX)
	@echo "============================================================"
	@echo "  Étape 3/4 : bib2gls — 1er passage"
	@echo "============================================================"
	@if [ -f $(MAIN_AUX) ]; then \
		$(BIB2GLS) $(BIB2GLS_OPTS) $(DOC_NAME); \
		echo "✅ bib2gls 1er passage OK"; \
	else \
		echo "⚠️ Fichier .aux introuvable"; \
	fi

$(MAIN_PDF): $(MAIN_TEX) $(MAIN_GLS) $(MAIN_BBL)
	@echo "============================================================"
	@echo "  Compilation finale"
	@echo "============================================================"
	@mkdir -p $(OUT_DIR)
	@echo "→ xelatex (1/3)"
	$(PDFLATEX) $(PDFLATEX_OPTS) $(MAIN_TEX)
	@echo "→ biber (relance)"
	-$(BIBER) $(BIBER_OPTS) $(DOC_NAME)
	@echo "→ bib2gls (2e passage)"
	-$(BIB2GLS) $(BIB2GLS_OPTS) $(DOC_NAME)
	@echo "→ xelatex (2/3)"
	$(PDFLATEX) $(PDFLATEX_OPTS) $(MAIN_TEX)
	@echo "→ xelatex (3/3) — stabilisation"
	$(PDFLATEX) $(PDFLATEX_OPTS) $(MAIN_TEX)
	@if [ -f $(BUILD_DIR)/$(DOC_NAME).pdf ]; then \
		cp $(BUILD_DIR)/$(DOC_NAME).pdf $(MAIN_PDF); \
		echo ""; \
		echo "✅ PDF généré : $(MAIN_PDF)"; \
		ls -lh $(MAIN_PDF); \
	else \
		echo ""; \
		echo "❌ ÉCHEC : le PDF n'a pas été généré."; \
		exit 1; \
	fi

index: clean_index $(MAIN_GLS) $(MAIN_BBL)

clean_index:
	@rm -f $(BUILD_DIR)/*.idx $(BUILD_DIR)/*.ind $(BUILD_DIR)/*.glo \
	       $(BUILD_DIR)/*.gls $(BUILD_DIR)/*.glsdefs $(BUILD_DIR)/*.bbl \
	       $(BUILD_DIR)/*.bcf $(BUILD_DIR)/*.glg $(BUILD_DIR)/*.glstex \
	       $(BUILD_DIR)/*.blg

analyse:
	@echo "=== Analyse des occurrences ==="
	$(PYTHON) $(SCRIPTS_DIR)/extraire_occurrences.py

manquants:
	@echo "=== Détection des termes manquants ==="
	$(PYTHON) $(SCRIPTS_DIR)/detecter_manquants.py

test:
	@echo "=== Test de conversion Pandoc ==="
	@mkdir -p $(BUILD_DIR)
	$(PANDOC) $(PANDOC_OPTS) -o $(BUILD_DIR)/test.tex $(MAIN_MD)
	@echo "✅ $(BUILD_DIR)/test.tex"

clean:
	@echo "============================================================"
	@echo "  Nettoyage temporaire"
	@echo "============================================================"
	rm -f $(BUILD_DIR)/*.aux $(BUILD_DIR)/*.log $(BUILD_DIR)/*.out $(BUILD_DIR)/*.toc \
	      $(BUILD_DIR)/*.idx $(BUILD_DIR)/*.ind $(BUILD_DIR)/*.ilg \
	      $(BUILD_DIR)/*.glo $(BUILD_DIR)/*.gls $(BUILD_DIR)/*.glg \
	      $(BUILD_DIR)/*.bbl $(BUILD_DIR)/*.bcf $(BUILD_DIR)/*.blg \
	      $(BUILD_DIR)/*.run.xml $(BUILD_DIR)/*.fls $(BUILD_DIR)/*.fdb_latexmk \
	      $(BUILD_DIR)/*.synctex.gz $(BUILD_DIR)/*.xdv $(BUILD_DIR)/*.glsdefs \
	      $(BUILD_DIR)/*.glstex
	@echo "✅ Nettoyé"

cleanall: clean
	@echo "============================================================"
	@echo "  Nettoyage complet"
	@echo "============================================================"
	rm -rf $(BUILD_DIR) $(OUT_DIR)
	rm -f $(MAIN_MD)
	@echo "✅ Tout nettoyé (build/, out/, src/*_indexe.md)"

help:
	@echo "============================================================"
	@echo "  Makefile — Markdown → LaTeX → PDF (bib2gls + biber)"
	@echo "  Document courant : $(DOC_NAME)"
	@echo "============================================================"
	@echo "  make -f Makefile.complet.mk pdf          → PDF complet"
	@echo "  make -f Makefile.complet.mk inserer      → génère le Markdown indexé (\\glsadd)"
	@echo "  make -f Makefile.complet.mk index        → régénère uniquement les index"
	@echo "  make -f Makefile.complet.mk analyse      → occurrences des termes"
	@echo "  make -f Makefile.complet.mk manquants    → termes absents du texte"
	@echo "  make -f Makefile.complet.mk test         → test de conversion Pandoc"
	@echo "  make -f Makefile.complet.mk clean        → nettoyage temporaire"
	@echo "  make -f Makefile.complet.mk cleanall     → nettoyage total"
