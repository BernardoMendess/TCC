# Apache Jena Fuseki 5.6.0 sobre Eclipse Temurin Java 21 (Alpine)
# Escolha da versão: 5.6.0 suporta User-Agent em consultas federadas SERVICE
# (Wikidata WDQS), inclui Web UI completa (webapp/) na porta 3030, CORS nativo
# e compatibilidade comprovada com TDB2 + InfModel + OWLMicroFBRuleReasoner.

FROM eclipse-temurin:21-jre-alpine

ARG FUSEKI_VERSION=5.6.0
ARG FUSEKI_SHA512=53dfe13cdd5f6387a0c62917e275fde2cd2e2f2052bfe7515384934f24915228b8512a2dd2b50b7060cc300c976254349d991fcea239484cae48e0a59d67cd54

ENV FUSEKI_HOME=/jena-fuseki \
    FUSEKI_BASE=/fuseki \
    JVM_ARGS="-Xmx2g"

RUN apk add --no-cache bash curl tar ca-certificates \
    && mkdir -p "${FUSEKI_HOME}" "${FUSEKI_BASE}/databases" "${FUSEKI_BASE}/logs" "${FUSEKI_BASE}/configuration" "${FUSEKI_BASE}/backups" \
    && curl -fsSL "https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-${FUSEKI_VERSION}.tar.gz" -o /tmp/fuseki.tar.gz \
    && echo "${FUSEKI_SHA512}  /tmp/fuseki.tar.gz" | sha512sum -c - \
    && tar -xzf /tmp/fuseki.tar.gz -C "${FUSEKI_HOME}" --strip-components=1 \
    && rm -f /tmp/fuseki.tar.gz \
    && chmod +x "${FUSEKI_HOME}/fuseki-server"

WORKDIR /fuseki

EXPOSE 3030

# Executa o Fuseki standalone (com Web UI em / e endpoints definidos em config.ttl).
# CORS vem habilitado por padrão no Fuseki 4.1+/5.x.
CMD ["/jena-fuseki/fuseki-server", "--config=/fuseki/config.ttl"]
