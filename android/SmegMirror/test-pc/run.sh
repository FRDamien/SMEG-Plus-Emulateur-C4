#!/usr/bin/env bash
# Banc d'essai PC : compile HttpServer/Page/FrameSource (sans Android) + TestServer, puis lance.
# Usage : ./test-pc/run.sh [port] [jpeg]     puis http://localhost:8080/
#         ECRAN=1080x2400 ./test-pc/run.sh   (écran simulé pour /input, défaut 2400x1080 paysage)
#         ./test-pc/run.sh test              (tests unitaires de Coords)
set -euo pipefail
cd "$(dirname "$0")/.."
SRC=src/main/java/fr/smeg/mirror
rm -rf build/test-pc && mkdir -p build/test-pc
javac -encoding UTF-8 -d build/test-pc $SRC/FrameSource.java $SRC/HttpServer.java $SRC/Page.java $SRC/Coords.java test-pc/TestServer.java test-pc/CoordsTest.java
if [ "${1:-}" = test ]; then exec java -cp build/test-pc fr.smeg.mirror.CoordsTest; fi
exec java ${ECRAN:+-Decran=$ECRAN} -cp build/test-pc fr.smeg.mirror.TestServer "$@"
