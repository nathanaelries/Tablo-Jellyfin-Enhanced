FROM docker.io/library/node:24-alpine AS upstream
WORKDIR /app
RUN apk add --no-cache git python3
RUN git init -q && git fetch --depth 1 https://github.com/hearhellacopters/tablo2plex.git 9e521a51c8d9a9a1305e950c2da5b51d5d7d623e && git checkout -q FETCH_HEAD -- app.js src package.json
COPY bridge/*.py /tmp/
RUN python3 /tmp/apply.py
COPY bridge/*.js /app/src/
RUN node --check src/Device.js && node --check src/timed-feed.js && node --check src/resilient.js
RUN npm pkg set dependencies.keypress=https://codeload.github.com/hearhellacopters/keypress/tar.gz/7d97416adb404547d07569e6cf5895638690b7a1 dependencies.commander=^12.1.0 && npm pkg delete devDependencies && npm install --omit=dev --ignore-scripts --no-fund --no-audit --fetch-retries=2

FROM docker.io/library/node:24-alpine
RUN apk add --no-cache ffmpeg
COPY --from=upstream /app/app.js /app/package.json /app/
COPY --from=upstream /app/src /app/src
COPY --from=upstream /app/node_modules /app/node_modules
ENV TABLO_REDISCOVER=true IP_ADDRESS=127.0.0.1 PORT=18181 OUT_DIR=/output CREATE_XML=true GUIDE_DAYS=7 GUIDE_UPDATE_INTERVAL=12 SAVE_LOG=false INCLUDE_OTT=true
WORKDIR /output
CMD ["node","/app/app.js"]
