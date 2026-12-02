# Copyright 2026 UT-Battelle, LLC
# SPDX-License-Identifier: Apache-2.0

import os, re, sys, json
from typing import Dict, List
from utils.general_utils import (strip_markers, upper_snake, to_env_value,
                             load_env_to_pairs, dump_env_pairs, upsert_env_pairs,
                             section_outdir)
from utils.constants import (SERVER_ENV_MAP, DOCKER_ENV_FILE_KEY, DOCKER_ENV_TEMPLATE,
                             DOCKER_SETUP_DIR, DOCKER_ENV_MAP)

"""
Web server artifacts: .env_server updater, optional system-user JSON
rewriter and optional Docker Compose .env writer, using values from the
'web server' YAML section.
"""

def update_server_env(ws: dict, yaml_dir: str, setup_files_rel: List[str]) -> str:
    """
    Update/create .env_server using the 'web server' YAML section.

    Also injects 'SETUP_FILES' with the list of generated config paths (relative).
    """

    out_dir = section_outdir(yaml_dir, ws, default="./")
    env_path = os.path.join(out_dir, ".env_server")
    pairs = load_env_to_pairs(env_path)

    updates: Dict[str, str] = {}
    for human_key, v in (ws or {}).items():
        if isinstance(v, dict):  # skip nested sections
            continue
        if strip_markers(human_key).lower().startswith("config directory path"):
            continue
        if strip_markers(human_key).lower() == DOCKER_ENV_FILE_KEY:
            continue
        human_clean = strip_markers(human_key)
        human_any = re.sub(r"\s*\([^)]*\)\s*", "", human_key).strip()
        key_lc, key2_lc = human_clean.lower(), human_any.lower()
        env_key = SERVER_ENV_MAP.get(key_lc) or SERVER_ENV_MAP.get(key2_lc) or upper_snake(human_any or human_clean)
        updates[env_key] = to_env_value(v)

    if setup_files_rel:
        updates["SETUP_FILES"] = ",".join(setup_files_rel)

    pairs = upsert_env_pairs(pairs, updates)
    dump_env_pairs(env_path, pairs)
    return env_path

def update_system_users_json(ws: dict, yaml_dir: str) -> str | None:
    """
    Rewrite seeded system-user JSON, creating it if missing; return path or None.

    Expected file name: '20211103151730-system-user.json' in the resolved
    server output directory. Entries are replaced, not merged.
    """

    if "system users*" not in (ws or {}):
        return None
    out_dir = section_outdir(yaml_dir, ws, default="./")
    json_abs = os.path.join(out_dir, "20211103151730-system-user.json")
    if os.path.exists(json_abs):
        with open(json_abs, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        os.makedirs(out_dir, exist_ok=True)
        data = {"table": "User", "type": "upsert", "id": "id", "data": []}
    data["data"] = []
    for _, u in (ws.get("system users*") or {}).items():
        data["data"].append({
            "id": str(len(data["data"]) + 1),
            "name": u.get("name", ""),
            "email": u.get("email", ""),
            "password": u.get("password", ""),
            "role": u.get("role", ""),
            "preferences": {},
            "bldgAccess": u.get("building access", {}),
            "readOnly": u.get("read only", False) if u.get("role", "") == "admin" else u.get("read only", True) 
        })

    with open(json_abs, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=4)
    return json_abs

def write_docker_env(ws: dict, yaml_dir: str, unit_files: List[str]) -> str | None:
    """
    Write the stack's Docker Compose .env if 'docker env file' is set; return its path or None.

    Three layers, each overriding the one before, keys matched exactly:
      1. the keys and comments of web-app/.env.example, found under the .env's directory;
      2. the values already in the .env (keys outside the template are kept, at the end);
      3. the YAML values in DOCKER_ENV_MAP, and SETUP_FILES for the generated unit configs.
    """

    key = next((k for k in (ws or {}) if strip_markers(k).lower() == DOCKER_ENV_FILE_KEY), None)
    if not key or not ws.get(key):
        return None
    env_path = os.path.abspath(os.path.join(yaml_dir, str(ws[key])))
    template = os.path.join(os.path.dirname(env_path), *DOCKER_ENV_TEMPLATE)
    if not os.path.exists(template):
        print(f"[WARN] template {template} not found; writing {env_path} without it", file=sys.stderr)
    pairs = [(k, v.rstrip("\r")) for k, v in load_env_to_pairs(template)]
    index = {k: i for i, (k, _) in enumerate(pairs) if k}

    def put(k: str, v: str) -> None:
        if k in index:
            pairs[index[k]] = (k, v)
        else:
            index[k] = len(pairs)
            pairs.append((k, v))

    for k, v in load_env_to_pairs(env_path):
        if k:
            put(k, v)
    for human_key, v in (ws or {}).items():
        if isinstance(v, dict):
            continue
        name = re.sub(r"\s*\([^)]*\)\s*", "", strip_markers(human_key)).strip().lower()
        if name in DOCKER_ENV_MAP:
            put(DOCKER_ENV_MAP[name], to_env_value(v))
    if unit_files:
        put("SETUP_FILES", ",".join(f"{DOCKER_SETUP_DIR}/{os.path.basename(p)}" for p in unit_files))

    dump_env_pairs(env_path, pairs)
    return env_path
