#!/bin/bash
# Compila el paper a PDF en Kaggle (CPU + Internet):
#   !cd /kaggle/working && rm -rf palabits && git clone -q -b borrador-paper https://github.com/devpala/palabits && bash palabits/paper/compilar_kaggle.sh
cd /kaggle/working/palabits/paper || exit 1
apt-get -qq update > /dev/null && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y texlive-latex-extra texlive-fonts-recommended cm-super zip poppler-utils > /dev/null
pdflatex -interaction=nonstopmode main.tex > /dev/null
bibtex main
pdflatex -interaction=nonstopmode main.tex > /dev/null
pdflatex -interaction=nonstopmode main.tex > /dev/null
pdflatex -interaction=nonstopmode main.tex > log_final.txt
grep -E "^!|Warning|undefined" main.log | sort | uniq -c | head -40
cp main.pdf /kaggle/working/paper_palabits_guard.pdf && ls -l /kaggle/working/paper_palabits_guard.pdf
pdfinfo main.pdf 2>/dev/null | grep Pages

# Paquete para arXiv: solo main.tex + main.bbl. Se prueba desde cero en una carpeta vacía, sin bibtex.
Z=/kaggle/working/palabits_guard_arxiv.zip; P=/kaggle/working/prueba_arxiv
rm -rf "$Z" "$P" && zip -q -j "$Z" main.tex main.bbl && mkdir "$P" && unzip -q "$Z" -d "$P"
(cd "$P" && for i in 1 2 3; do pdflatex -interaction=nonstopmode -halt-on-error main.tex > salida.txt || echo "ERROR EN LA PASADA $i"; done
 grep -E "^!|Warning|undefined" main.log | sort | uniq -c; pdfinfo main.pdf | grep Pages; pdffonts main.pdf | grep -c "Type 3")
pdftotext main.pdf a.txt; pdftotext "$P/main.pdf" b.txt; cmp a.txt b.txt && echo "ARXIV: MISMO TEXTO QUE EL PDF"
unzip -l "$Z"; sha256sum "$Z"; rm -rf "$P"
echo "################ FIN"
