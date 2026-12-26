#!/bin/bash
# Compila el paper a PDF en Kaggle (CPU + Internet):
#   !cd /kaggle/working && rm -rf palabits && git clone -q -b borrador-paper https://github.com/devpala/palabits && bash palabits/paper/compilar_kaggle.sh
cd /kaggle/working/palabits/paper || exit 1
apt-get -qq update > /dev/null && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y texlive-latex-extra texlive-fonts-recommended > /dev/null
pdflatex -interaction=nonstopmode main.tex > /dev/null
bibtex main
pdflatex -interaction=nonstopmode main.tex > /dev/null
pdflatex -interaction=nonstopmode main.tex > /dev/null
pdflatex -interaction=nonstopmode main.tex > log_final.txt
grep -E "^!|Warning|undefined" main.log | sort | uniq -c | head -40
cp main.pdf /kaggle/working/paper_palabits_guard.pdf && ls -l /kaggle/working/paper_palabits_guard.pdf
pdfinfo main.pdf 2>/dev/null | grep Pages
echo "################ FIN"
