#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR="$HOME/Hybrid-DataCenter-LeafSpine-Simulator"
REPO_NAME="Hybrid-DataCenter-LeafSpine-Simulator"
DESCRIPTION="Leaf-spine network simulator for performance, throughput and failover evaluation of a centralized-hybrid data center architecture."
VISIBILITY="public"

log() {
    printf '\n[%s] %s\n' "$(date '+%H:%M:%S')" "$*"
}

fail() {
    printf '\n[ERROR] %s\n' "$*" >&2
    exit 1
}

trap 'fail "El proceso se detuvo en la línea $LINENO. Revise el mensaje mostrado inmediatamente antes."' ERR

install_gh() {
    if command -v gh >/dev/null 2>&1; then
        log "GitHub CLI ya está instalado: $(gh --version | head -n1)"
        return
    fi

    log "Instalando GitHub CLI desde el repositorio oficial..."

    (type -p wget >/dev/null || (sudo apt-get update && sudo apt-get install -y wget)) \
        && sudo mkdir -p -m 755 /etc/apt/keyrings \
        && tmp_key="$(mktemp)" \
        && wget -nv -O"$tmp_key" https://cli.github.com/packages/githubcli-archive-keyring.gpg \
        && cat "$tmp_key" | sudo tee /etc/apt/keyrings/githubcli-archive-keyring.gpg >/dev/null \
        && rm -f "$tmp_key" \
        && sudo chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg \
        && sudo mkdir -p -m 755 /etc/apt/sources.list.d \
        && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
            | sudo tee /etc/apt/sources.list.d/github-cli.list >/dev/null \
        && sudo apt-get update \
        && sudo apt-get install -y gh
}

validate_project() {
    log "Validando la estructura del proyecto..."

    cd "$PROJECT_DIR" || fail "No existe $PROJECT_DIR"

    required_files=(
        ".gitignore"
        "README.md"
        "SYSTEM_REQUIREMENTS.md"
        "requirements.txt"
        "scripts/cleanup.sh"
        "scripts/dc_sim_fase2.py"
        "scripts/ensure_deps.sh"
        "scripts/fase2_make_all.py"
        "scripts/run_all.sh"
        "results/S0.csv"
        "results/S1.csv"
        "results/S2.csv"
        "results/tabla_bench_fase2.csv"
        "results/Fig_B1_perdida.png"
        "results/Fig_B1_rtt_p50.png"
        "results/Fig_B1_rtt_p95.png"
        "results/Fig_B2_failover.png"
        "results/Fig_B2_throughput.png"
    )

    for file in "${required_files[@]}"; do
        [[ -f "$file" ]] || fail "Falta el archivo requerido: $file"
    done

    [[ "$(wc -l < README.md)" -gt 100 ]] \
        || fail "README.md parece incompleto."

    python3 -m py_compile scripts/dc_sim_fase2.py scripts/fase2_make_all.py
    bash -n scripts/cleanup.sh
    bash -n scripts/ensure_deps.sh
    bash -n scripts/run_all.sh

    chmod +x scripts/*.sh scripts/*.py

    log "Validación completada."
}

authenticate_github() {
    if gh auth status --hostname github.com >/dev/null 2>&1; then
        log "La sesión de GitHub ya está autenticada."
    else
        log "Se abrirá la autenticación oficial de GitHub."
        printf '\nAutoriza la cuenta carloskoo en el navegador cuando GitHub lo solicite.\n\n'
        gh auth login \
            --hostname github.com \
            --git-protocol https \
            --web
    fi

    gh auth setup-git
}

prepare_git() {
    log "Preparando el repositorio Git local..."

    cd "$PROJECT_DIR"

    if [[ ! -d .git ]]; then
        git init
    fi

    if git rev-parse --verify HEAD >/dev/null 2>&1; then
        git branch -M main
    else
        git symbolic-ref HEAD refs/heads/main
    fi

    github_login="$(gh api user --jq '.login')"
    github_name="$(gh api user --jq '.name // empty')"
    github_email="$(gh api user --jq '.email // empty')"

    [[ -n "$github_name" ]] || github_name="$github_login"
    [[ -n "$github_email" ]] || github_email="${github_login}@users.noreply.github.com"

    git config user.name "$github_name"
    git config user.email "$github_email"

    rm -f encabezado.txt Hybrid-DataCenter-GitHub-files.zip

    git add -A

    if git diff --cached --quiet; then
        if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
            fail "No hay archivos disponibles para crear el primer commit."
        fi
        log "No hay cambios nuevos que confirmar."
    else
        git commit -m "Initial release of hybrid data center leaf-spine simulator"
    fi
}

publish_repository() {
    cd "$PROJECT_DIR"

    owner="$(gh api user --jq '.login')"
    full_repo="$owner/$REPO_NAME"
    remote_url="https://github.com/$full_repo.git"

    if gh repo view "$full_repo" >/dev/null 2>&1; then
        log "El repositorio remoto ya existe: $full_repo"
    else
        log "Creando el repositorio público $full_repo..."
        gh repo create "$full_repo" \
            --"$VISIBILITY" \
            --description "$DESCRIPTION"
    fi

    if git remote get-url origin >/dev/null 2>&1; then
        git remote set-url origin "$remote_url"
    else
        git remote add origin "$remote_url"
    fi

    log "Enviando todos los archivos a GitHub..."
    git push -u origin main

    log "Verificando la publicación..."
    gh repo view "$full_repo" --web

    printf '\n============================================================\n'
    printf 'PUBLICACIÓN COMPLETADA\n'
    printf 'Repositorio: https://github.com/%s\n' "$full_repo"
    printf 'Rama: main\n'
    printf '============================================================\n'
}

main() {
    validate_project
    install_gh
    authenticate_github
    prepare_git
    publish_repository
}

main "$@"
