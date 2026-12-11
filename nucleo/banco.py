"""Banco SQLite: criação das 10 tabelas da seção 6 e acesso básico.

Grupos:
- Parâmetros (espelho dos YAML): pacote, item_pacote, documento_tipo
- Lançamento: competencia, atendimento, item_cobrado, verificacao_documento, item_extra
- Resultado: apontamento (descartável), decisao (permanente)
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from .parametros import Parametros

PASTA_DADOS = Path(__file__).resolve().parent.parent / "dados"
CAMINHO_PADRAO = PASTA_DADOS / "fiscalizacao.db"
VARIAVEL_BANCO = "FISCALIZACAO_DB"     # organização antiga: o banco do HUEB (com os usuários dentro)
VARIAVEL_DADOS = "FISCALIZACAO_DADOS"  # organização nova (revisão v3, 1.1): a pasta raiz dos dados
NOME_BANCO = "fiscalizacao.db"
NOME_ACESSO = "acesso.db"
PASTA_DADOS_REAL = Path.home() / "fiscalizacao-dados"   # onde ficam os dados de verdade neste computador


class ContratoErrado(RuntimeError):
    """O banco aberto é de outro contrato (meta.contrato_id): parar antes de calcular com os preços errados."""


# Organização dos bancos (revisão v3, 1.1). Lida a cada chamada: as variáveis sobrevivem à recarga dos módulos.
#
#   nova (FISCALIZACAO_DADOS):  <raiz>\acesso.db                         usuários, login e registro de ações
#                               <raiz>\contratos\<contrato>\fiscalizacao.db   um banco por contrato (+ backups\)
#   antiga (só FISCALIZACAO_DB): o banco do HUEB guarda também os usuários; os outros contratos ficam ao lado
#                                (fiscalizacao_055052-2025.db). Aceita na transição, com aviso na tela.
#   sem variável nenhuma:        organização nova dentro de dados\ do projeto (Streamlit Cloud, testes manuais).

class OrganizacaoNovaJaExiste(RuntimeError):
    """Só FISCALIZACAO_DB definida, mas a organização nova já existe ao lado (revisão v4, 0.3): abrir os bancos
    antigos faria o auditor trabalhar sobre dados velhos."""


def organizacao_antiga() -> bool:
    if os.environ.get(VARIAVEL_DADOS) or not os.environ.get(VARIAVEL_BANCO):
        return False
    pasta = Path(os.environ[VARIAVEL_BANCO]).parent
    nova = [p for p in (pasta / "dados" / "contratos", pasta / "contratos", pasta / NOME_ACESSO,
                        pasta / "dados" / NOME_ACESSO) if p.exists()]
    if nova:
        raise OrganizacaoNovaJaExiste(
            f"A organização nova dos bancos já existe ({nova[0]}); defina FISCALIZACAO_DADOS com a pasta dela "
            f"(ex.: setx FISCALIZACAO_DADOS \"{pasta / 'dados'}\") e abra um terminal novo. Nenhum banco foi aberto.")
    return True


def raiz_dados() -> Path:
    """Pasta raiz da organização nova (FISCALIZACAO_DADOS, ou dados\\ do projeto)."""
    return Path(os.environ[VARIAVEL_DADOS]) if os.environ.get(VARIAVEL_DADOS) else PASTA_DADOS


def caminho_contrato(contrato_id: str) -> Path:
    """Banco de um contrato. Cada contrato tem o seu arquivo; o esquema é o mesmo (migração 11: recurso de glosa)."""
    from .parametros import CONTRATO_PADRAO
    if organizacao_antiga():
        base = Path(os.environ[VARIAVEL_BANCO])
        if contrato_id == CONTRATO_PADRAO:
            return base
        return base.parent / f"{base.stem}_{contrato_id}{base.suffix or '.db'}"
    return raiz_dados() / "contratos" / contrato_id / NOME_BANCO


def caminho_acesso() -> Path:
    """Banco dos usuários, do login e do registro de todas as ações (fora de qualquer contrato)."""
    from .parametros import CONTRATO_PADRAO
    if organizacao_antiga():
        return caminho_contrato(CONTRATO_PADRAO)
    return raiz_dados() / NOME_ACESSO


def caminho_padrao() -> Path:
    """Banco usado quando nenhum caminho é passado: o do contrato padrão (HUEB)."""
    from .parametros import CONTRATO_PADRAO
    return caminho_contrato(CONTRATO_PADRAO)


def contrato_do_caminho(caminho: Path | None) -> str | None:
    """Contrato de um arquivo de banco pela posição dele (organização nova ou antiga). None se não der para saber."""
    if caminho is None:
        return None
    from .parametros import CONTRATO_PADRAO, contratos_disponiveis
    caminho = Path(caminho)
    if caminho.parent.parent.name == "contratos" and caminho.parent.name in contratos_disponiveis():
        return caminho.parent.name
    for cid in contratos_disponiveis():
        if caminho.stem.endswith(f"_{cid}"):
            return cid
    if organizacao_antiga() and _mesmo_arquivo(caminho, Path(os.environ[VARIAVEL_BANCO])):
        return CONTRATO_PADRAO
    return None


def _mesmo_arquivo(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def dados_reais(caminho: Path | None = None) -> bool:
    """O banco em uso é o de verdade (na pasta fiscalizacao-dados, fora de dev\\)? Para a faixa do topo (0.1)."""
    caminho = Path(caminho or caminho_acesso())
    try:
        rel = caminho.resolve().relative_to(PASTA_DADOS_REAL.resolve())
    except (ValueError, OSError):
        return False
    return not rel.parts or rel.parts[0].lower() != "dev"


def copia_de_desenvolvimento(caminho: Path | None = None) -> bool:
    """O banco em uso é a cópia fiscalizacao-dados\\dev\\? Ela é cópia dos dados REAIS (nomes, chaves, AIH): a faixa
    do topo diz isso, para ninguém tratar como dado fictício (revisão v6, 0.7)."""
    caminho = Path(caminho or caminho_acesso())
    try:
        rel = caminho.resolve().relative_to(PASTA_DADOS_REAL.resolve())
    except (ValueError, OSError):
        return False
    return bool(rel.parts) and rel.parts[0].lower() == "dev"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS pacote (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    sigtap_principal TEXT NOT NULL,
    valor_total REAL NOT NULL,
    internacao_minima_h INTEGER NOT NULL,
    tem_oci INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS item_pacote (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pacote_id INTEGER NOT NULL REFERENCES pacote(id),
    sigtap TEXT NOT NULL,
    descricao TEXT NOT NULL,
    qtd_prevista INTEGER NOT NULL,
    valor_unitario REAL NOT NULL,
    vigencia_inicio TEXT NOT NULL,
    vigencia_fim TEXT
);

CREATE TABLE IF NOT EXISTS documento_tipo (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    pacotes TEXT NOT NULL,          -- lista JSON
    item_sigtap TEXT,               -- NULL = geral
    clausula TEXT,
    ordem INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS competencia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mes INTEGER NOT NULL,
    ano INTEGER NOT NULL,
    rotulo TEXT NOT NULL,           -- como veio no cabeçalho: "08/2026"
    processo_sei TEXT,
    data_recebimento TEXT,
    reclamacoes_ouvidoria INTEGER DEFAULT 0,
    arquivo_importado TEXT,
    total_declarado REAL,
    status TEXT NOT NULL DEFAULT 'aberta',   -- aberta, em_analise, fechada
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS atendimento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    competencia_id INTEGER NOT NULL REFERENCES competencia(id) ON DELETE CASCADE,
    ordem INTEGER,
    nome TEXT NOT NULL,
    chave_sisreg TEXT,
    data_nascimento TEXT,
    aih_planilha TEXT,
    valor_aih REAL,
    pacote_id INTEGER REFERENCES pacote(id),
    sigtap_importado TEXT,
    procedimento_importado TEXT,
    valor_cobrado REAL,
    data_autorizacao TEXT,
    data_encaminhamento TEXT,
    data_consulta_pre TEXT,
    data_admissao TEXT,
    data_alta TEXT,
    data_resultado_ap TEXT,
    data_consulta_pos_1 TEXT,
    data_consulta_pos_2 TEXT,
    houve_complicacao INTEGER DEFAULT 0,
    houve_obito INTEGER DEFAULT 0,
    risco_cardiologista INTEGER DEFAULT 1,
    risco_indicou_uti INTEGER DEFAULT 0,
    justificativa_alta_precoce TEXT,
    itens_declarados TEXT,
    correcoes TEXT DEFAULT '{}',    -- JSON: campo -> valor conforme prontuário (R17)
    observacao_rascunho TEXT,
    observacao_final TEXT,          -- NULL = usa o rascunho
    status TEXT NOT NULL DEFAULT 'nao_iniciado'  -- nao_iniciado, em_conferencia, conferido, com_pendencia
);
CREATE INDEX IF NOT EXISTS ix_atend_chave ON atendimento(chave_sisreg);
CREATE INDEX IF NOT EXISTS ix_atend_aih ON atendimento(aih_planilha);

CREATE TABLE IF NOT EXISTS item_cobrado (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    atendimento_id INTEGER NOT NULL REFERENCES atendimento(id) ON DELETE CASCADE,
    sigtap TEXT NOT NULL,
    qtd_cobrada INTEGER NOT NULL,
    valor_cobrado REAL NOT NULL,
    UNIQUE(atendimento_id, sigtap)
);

CREATE TABLE IF NOT EXISTS verificacao_documento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    atendimento_id INTEGER NOT NULL REFERENCES atendimento(id) ON DELETE CASCADE,
    documento_id TEXT NOT NULL REFERENCES documento_tipo(id),
    status TEXT,                    -- presente, ausente, irregular, nao_se_aplica (NULL = não conferido)
    data_documento TEXT,
    motivo_irregularidade TEXT,
    observacao TEXT,
    UNIQUE(atendimento_id, documento_id)
);

CREATE TABLE IF NOT EXISTS item_extra (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    atendimento_id INTEGER NOT NULL REFERENCES atendimento(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL,             -- tc, usg, complicacao, uti
    sigtap TEXT,
    qtd INTEGER NOT NULL DEFAULT 1,
    valor_cobrado REAL NOT NULL DEFAULT 0,
    tem_justificativa INTEGER NOT NULL DEFAULT 0,
    data_exame_previo TEXT,
    data_exame TEXT
);

CREATE TABLE IF NOT EXISTS apontamento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    atendimento_id INTEGER NOT NULL REFERENCES atendimento(id) ON DELETE CASCADE,
    chave TEXT NOT NULL,            -- estável entre validações: regra|item|detalhe
    regra TEXT NOT NULL,
    efeito TEXT NOT NULL,           -- glosa_total, glosa_item, alerta, observacao, bloqueio
    item_sigtap TEXT,
    qtd INTEGER DEFAULT 0,
    valor_em_risco REAL DEFAULT 0,
    mensagem TEXT NOT NULL,
    clausula TEXT,
    docs TEXT,                      -- JSON: documentos envolvidos (usado na observação)
    criado_em TEXT NOT NULL,
    UNIQUE(atendimento_id, chave)
);

CREATE TABLE IF NOT EXISTS decisao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    atendimento_id INTEGER NOT NULL REFERENCES atendimento(id) ON DELETE CASCADE,
    chave_apontamento TEXT NOT NULL,
    regra TEXT NOT NULL,
    decisao TEXT NOT NULL,          -- glosar, aceitar (sobrestar: legado, recusado pelo serviço)
    item_sigtap TEXT,
    qtd INTEGER DEFAULT 0,
    valor_final REAL DEFAULT 0,
    justificativa TEXT,
    decidido_em TEXT NOT NULL,
    orfa INTEGER NOT NULL DEFAULT 0,
    UNIQUE(atendimento_id, chave_apontamento)
);
"""


# Valores aceitos em cada coluna de situação (migração 6). NULL em verificacao_documento.status = não conferido.
VALORES_VALIDOS = {
    ("atendimento", "status"): ("nao_iniciado", "em_conferencia", "conferido", "com_pendencia"),
    ("competencia", "status"): ("aberta", "em_analise", "fechada"),
    ("verificacao_documento", "status"): ("presente", "ausente", "irregular", "nao_se_aplica"),
    ("apontamento", "efeito"): ("glosa_total", "glosa_item", "alerta", "observacao", "bloqueio"),
    # "sobrestar" ainda passa pelo gatilho do banco (migração 6) porque o esquema está congelado na migração 10.
    # Inofensivo: servico.decidir só aceita glosar/aceitar e a importação para o web recusa (revisão v3, 4.3).
    ("decisao", "decisao"): ("glosar", "aceitar", "sobrestar"),
}
# Papéis de acesso (migração 10). Fora de VALORES_VALIDOS porque a tabela usuario só nasce na migração 10.
PAPEIS = ("admin", "auditor")


def _gatilhos_de_valor(tabela: str, coluna: str, valores: tuple[str, ...]) -> list[str]:
    lista = ", ".join(f"'{v}'" for v in valores)
    cond = f"NEW.{coluna} IS NOT NULL AND NEW.{coluna} NOT IN ({lista})"
    msg = f"valor inválido em {tabela}.{coluna}"
    return [f"CREATE TRIGGER IF NOT EXISTS chk_{tabela}_{coluna}_{op.lower()} BEFORE {op} "
            f"{'OF ' + coluna + ' ' if op == 'UPDATE' else ''}ON {tabela} WHEN {cond} "
            f"BEGIN SELECT RAISE(ABORT, '{msg}'); END" for op in ("INSERT", "UPDATE")]


# Migrações: cada uma roda uma única vez, em ordem, e grava a versão em PRAGMA user_version.
# ESQUEMA acima é a versão 1 (como o banco nasceu); toda mudança nova entra AQUI, nunca no ESQUEMA,
# para que bancos já existentes recebam a mesma alteração que os novos.
MIGRACOES: list[tuple[int, str, list[str]]] = [
    (2, "Decisão guarda o valor proposto e pode ficar desatualizada (C1)", [
        "ALTER TABLE decisao ADD COLUMN valor_proposto REAL",
        "ALTER TABLE decisao ADD COLUMN qtd_proposta INTEGER",
        "ALTER TABLE decisao ADD COLUMN desatualizada INTEGER NOT NULL DEFAULT 0",
    ]),
    (3, "Registro de fechamento e reabertura de competência (C4)", [
        """CREATE TABLE IF NOT EXISTS evento_competencia (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            competencia_id INTEGER NOT NULL REFERENCES competencia(id) ON DELETE CASCADE,
            tipo TEXT NOT NULL,             -- fechamento, reabertura
            justificativa TEXT,
            em TEXT NOT NULL
        )""",
    ]),
    (4, "Data em que a competência foi validada (M8)", [
        "ALTER TABLE competencia ADD COLUMN validada_em TEXT",
    ]),
    (5, "Rascunho de referência do texto final editado à mão (M7)", [
        "ALTER TABLE atendimento ADD COLUMN observacao_base TEXT",
    ]),
    (6, "Só valores válidos em status, efeito e decisão (B3)", [
        # Gatilhos fazem o papel de CHECK: o SQLite não acrescenta CHECK a tabela existente sem recriá-la.
        sql for (tabela, coluna), valores in VALORES_VALIDOS.items() for sql in _gatilhos_de_valor(tabela, coluna, valores)
    ]),
    (7, "Item cobrado guarda quais documentos (consultas) o hospital cobrou", [
        "ALTER TABLE item_cobrado ADD COLUMN documentos TEXT",   # lista JSON; NULL = deduzir da OBSERVAÇÃO
    ]),
    (8, "Versão das regras usada nos apontamentos gravados", [
        "CREATE TABLE IF NOT EXISTS meta (chave TEXT PRIMARY KEY, valor TEXT)",
    ]),
    (9, "Números SEI da competência para o Relatório Analítico", [
        "ALTER TABLE competencia ADD COLUMN memorando_numero TEXT",
        "ALTER TABLE competencia ADD COLUMN memorando_sei TEXT",
        "ALTER TABLE competencia ADD COLUMN sei_planilha_faturamento TEXT",
        "ALTER TABLE competencia ADD COLUMN sei_planilha_analise TEXT",
    ]),
    (10, "Login: usuários autorizados, registro de ações e autor de cada decisão", [
        """CREATE TABLE IF NOT EXISTS usuario (
            email TEXT PRIMARY KEY,         -- sempre em minúsculas
            nome TEXT,
            papel TEXT NOT NULL,            -- admin, auditor
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_em TEXT NOT NULL,
            criado_por TEXT,
            ultimo_acesso TEXT
        )""",
        *_gatilhos_de_valor("usuario", "papel", PAPEIS),
        # Sem chave estrangeira de propósito: o registro sobrevive à exclusão da competência.
        """CREATE TABLE IF NOT EXISTS registro (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            em TEXT NOT NULL,
            por TEXT,                       -- e-mail de quem fez (NULL = antes do login ou rotina interna)
            acao TEXT NOT NULL,
            competencia_id INTEGER,
            atendimento_id INTEGER,
            detalhe TEXT
        )""",
        "CREATE INDEX IF NOT EXISTS idx_registro_em ON registro(em)",
        "ALTER TABLE decisao ADD COLUMN decidido_por TEXT",
        "ALTER TABLE evento_competencia ADD COLUMN por TEXT",
        "ALTER TABLE competencia ADD COLUMN importada_por TEXT",
    ]),
    # Recurso de glosa (Pedro, 11/12/2026). Só acrescenta: tabelas novas e duas colunas em competencia; nenhum dado
    # existente muda. O sistema web aceita o banco na 10 ou na 11 e recusa o que já tiver recurso, até ter o seu.
    (11, "Recurso de glosa da competência fechada e IMR gravado no fechamento", [
        # % do IMR (fração: 0.01 = 1%) e aprovado aplicados ao fechar: base do ressarcimento de IMR no recurso
        "ALTER TABLE competencia ADD COLUMN imr_percentual_fechamento REAL",
        "ALTER TABLE competencia ADD COLUMN aprovado_fechamento REAL",
        """CREATE TABLE IF NOT EXISTS recurso (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            competencia_id INTEGER NOT NULL UNIQUE REFERENCES competencia(id) ON DELETE CASCADE,
            numero TEXT,                    -- ofício/número do recurso do hospital
            sei TEXT,                       -- documento SEI do recurso
            arquivo TEXT,                   -- planilha do hospital importada
            situacao TEXT NOT NULL DEFAULT 'aberto',   -- aberto, fechado
            imr_percentual_regular REAL NOT NULL,      -- % do IMR aplicado na conta regular (fração)
            aprovado_regular REAL NOT NULL,            -- aprovado da conta regular (base do ressarcimento)
            dados_relatorio TEXT,           -- JSON: despacho, processo sigiloso, SEIs das planilhas, parágrafo opcional
            criado_em TEXT NOT NULL,
            criado_por TEXT,
            fechado_em TEXT,
            fechado_por TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS recurso_paciente (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recurso_id INTEGER NOT NULL REFERENCES recurso(id) ON DELETE CASCADE,
            atendimento_id INTEGER NOT NULL REFERENCES atendimento(id) ON DELETE CASCADE,
            recorre INTEGER NOT NULL DEFAULT 1,        -- 0 = o hospital aceitou a glosa (fica fora das saídas)
            valor_recursado REAL NOT NULL DEFAULT 0,
            glosa_regular REAL NOT NULL DEFAULT 0,     -- congelada ao abrir o recurso
            glosa_total_regular INTEGER NOT NULL DEFAULT 0,
            analise_inicial TEXT,                      -- "Análise Técnica Inicial" (congelada, editável)
            justificativa_hospital TEXT,               -- "Recurso de Glosa"
            observacao_rascunho TEXT,                  -- "Análise Técnica do Recurso de Glosa" automática
            observacao_final TEXT,                     -- editada pelo auditor (NULL = usa o rascunho)
            observacao_base TEXT,                      -- assinatura do rascunho sobre o qual o final foi editado
            linha_importada TEXT,                      -- JSON da linha da planilha do hospital
            status TEXT NOT NULL DEFAULT 'nao_iniciado',   -- nao_iniciado, em_conferencia, conferido
            UNIQUE(recurso_id, atendimento_id)
        )""",
        """CREATE TABLE IF NOT EXISTS recurso_documento (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recurso_paciente_id INTEGER NOT NULL REFERENCES recurso_paciente(id) ON DELETE CASCADE,
            documento_id TEXT NOT NULL,
            status TEXT,                    -- presente, ausente, irregular, nao_se_aplica (por cima do regular)
            data_documento TEXT,
            motivo_irregularidade TEXT,
            observacao TEXT,
            UNIQUE(recurso_paciente_id, documento_id)
        )""",
        """CREATE TABLE IF NOT EXISTS recurso_decisao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recurso_paciente_id INTEGER NOT NULL REFERENCES recurso_paciente(id) ON DELETE CASCADE,
            chave_apontamento TEXT NOT NULL,
            regra TEXT NOT NULL,
            decisao TEXT NOT NULL,          -- glosar, aceitar
            item_sigtap TEXT,
            qtd INTEGER DEFAULT 0,
            valor_final REAL DEFAULT 0,
            valor_proposto REAL,
            qtd_proposta INTEGER,
            justificativa TEXT,
            decidido_em TEXT NOT NULL,
            decidido_por TEXT,
            UNIQUE(recurso_paciente_id, chave_apontamento)
        )""",
        *_gatilhos_de_valor("recurso", "situacao", ("aberto", "fechado")),
        *_gatilhos_de_valor("recurso_paciente", "status", ("nao_iniciado", "em_conferencia", "conferido")),
        *_gatilhos_de_valor("recurso_documento", "status", ("presente", "ausente", "irregular", "nao_se_aplica")),
        *_gatilhos_de_valor("recurso_decisao", "decisao", ("glosar", "aceitar")),
    ]),
]
VERSAO_ATUAL = MIGRACOES[-1][0]


def migrar(conn: sqlite3.Connection) -> list[int]:
    """Aplica as migrações pendentes. Devolve as versões aplicadas agora."""
    versao = conn.execute("PRAGMA user_version").fetchone()[0] or 1
    aplicadas = []
    for v, _descricao, comandos in MIGRACOES:
        if v <= versao:
            continue
        with conn:   # cada migração é atômica
            for sql in comandos:
                conn.execute(sql)
            conn.execute(f"PRAGMA user_version = {v}")
        aplicadas.append(v)
    if not aplicadas and conn.execute("PRAGMA user_version").fetchone()[0] == 0:
        conn.execute("PRAGMA user_version = 1")
    return aplicadas


def conectar(caminho: Path | str | None = None, contrato_id: str | None = None) -> sqlite3.Connection:
    """Abre (e cria, se preciso) um banco. Com contrato_id (revisão v3, 1.2): banco novo grava meta.contrato_id;
    banco que já diz ser de outro contrato levanta ContratoErrado. Banco antigo sem a marca só é marcado se
    ainda estiver vazio; os com dados recebem a marca pelo scripts/organizar_bancos.py."""
    caminho = Path(caminho) if caminho else caminho_padrao()
    em_memoria = str(caminho) == ":memory:"
    if not em_memoria:
        caminho.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(caminho), check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")   # com vários usuários, espera a vez em vez de dar "banco travado"
    # Abertura leve (revisão v4, 1.5): banco que já está na versão atual não roda o esquema nem as migrações de novo
    # (o registro de ações abre o acesso.db a cada ação). journal_mode WAL fica gravado no arquivo.
    if em_memoria or conn.execute("PRAGMA user_version").fetchone()[0] != VERSAO_ATUAL:
        if not em_memoria:
            conn.execute("PRAGMA journal_mode = WAL")  # leituras não esperam as gravações de outra sessão
        conn.executescript(ESQUEMA)
        migrar(conn)
    if contrato_id:
        try:
            conferir_contrato(conn, contrato_id)
        except ContratoErrado:
            conn.close()
            raise
    return conn


def contrato_gravado(conn: sqlite3.Connection) -> str | None:
    r = conn.execute("SELECT valor FROM meta WHERE chave='contrato_id'").fetchone()
    return r[0] if r else None


def conferir_contrato(conn: sqlite3.Connection, contrato_id: str) -> None:
    gravado = contrato_gravado(conn)
    if gravado and gravado != contrato_id:
        raise ContratoErrado(f"Este banco é do contrato {gravado}, não do {contrato_id}: "
                             f"{caminho_do_banco(conn)}. Confira FISCALIZACAO_DADOS / FISCALIZACAO_DB.")
    if not gravado and not conn.execute("SELECT 1 FROM competencia LIMIT 1").fetchone():
        with conn:
            conn.execute("INSERT OR REPLACE INTO meta (chave, valor) VALUES ('contrato_id', ?)", (contrato_id,))


def sincronizar_parametros(conn: sqlite3.Connection, p: Parametros) -> None:
    """Espelha os YAML nas tabelas de parâmetros (fonte de verdade = YAML)."""
    with conn:
        conn.execute("DELETE FROM item_pacote")
        for pac in p.pacotes.values():
            conn.execute(
                "INSERT OR REPLACE INTO pacote VALUES (?,?,?,?,?,?)",
                (pac.id, pac.nome, pac.sigtap_principal, pac.valor_total,
                 pac.internacao_minima_h, int(pac.tem_oci)),
            )
            for it in pac.itens:
                for pr in it.precos:
                    conn.execute(
                        "INSERT INTO item_pacote (pacote_id, sigtap, descricao, qtd_prevista, valor_unitario,"
                        " vigencia_inicio, vigencia_fim) VALUES (?,?,?,?,?,?,?)",
                        (pac.id, it.sigtap, it.descricao, it.qtd_prevista, pr.valor,
                         pr.inicio.isoformat(), pr.fim.isoformat() if pr.fim else None),
                    )
        for d in p.documentos.values():
            item = None
            if d.escopo == "item":
                for pac in p.pacotes.values():
                    it = pac.item_do_documento(d.id)
                    if it:
                        item = it.sigtap
                        break
            conn.execute(
                "INSERT OR REPLACE INTO documento_tipo VALUES (?,?,?,?,?,?)",
                (d.id, d.nome, json.dumps(list(d.pacotes)), item, d.clausula, d.ordem),
            )


def agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def linhas(conn, sql, params=()) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def linha(conn, sql, params=()) -> dict | None:
    r = conn.execute(sql, params).fetchone()
    return dict(r) if r else None


def caminho_do_banco(conn: sqlite3.Connection) -> Path | None:
    """Arquivo da conexão (None para banco em memória)."""
    arquivo = next((r[2] for r in conn.execute("PRAGMA database_list") if r[1] == "main"), "")
    return Path(arquivo) if arquivo else None


def backup(conn: sqlite3.Connection | None = None, sufixo: str = "") -> Path | None:
    """Cópia consistente do banco (ao fechar ou excluir competência).

    Usa a API de backup do SQLite, que copia com segurança mesmo com o banco aberto
    (copiar o arquivo com shutil podia pegar uma escrita pela metade).
    """
    propria = conn is None   # conexão aberta aqui é fechada aqui (plano geral, opcionais)
    if propria:
        conn = sqlite3.connect(str(caminho_padrao()))
    # o backup fica em backups\ ao lado do próprio arquivo: na organização nova, dentro da pasta do contrato
    try:
        caminho = caminho_do_banco(conn)
        if caminho is None:
            return None
        destino = caminho.parent / "backups" / f"{caminho.stem}_{datetime.now():%Y%m%d_%H%M%S_%f}{sufixo}.db"
        destino.parent.mkdir(parents=True, exist_ok=True)
        alvo = sqlite3.connect(str(destino))
        try:
            conn.backup(alvo)
        finally:
            alvo.close()
        podar_backups(destino.parent, caminho.stem)
        return destino
    finally:
        if propria:
            conn.close()


# Retenção (revisão v6, 3.2; Pedro, 26/11/2026): as cópias de fechamento e de antes de excluir ficam sempre; as
# demais (antes de atualizar, antes de limpar...), só as 30 mais novas de cada banco.
BACKUPS_PERMANENTES = ("_fechada.db", "_antes_de_excluir.db", "_recurso_fechado.db")
BACKUPS_MANTIDOS = 30


def podar_backups(pasta: Path, stem: str, manter: int = BACKUPS_MANTIDOS) -> list[Path]:
    """Apaga as cópias avulsas mais antigas deste banco além das `manter` mais novas. Devolve as apagadas."""
    padrao = re.compile(re.escape(stem) + r"_\d{8}_\d{6}_\d+.*\.db$")
    avulsas = sorted((f for f in pasta.glob(f"{stem}_*.db")
                      if padrao.match(f.name) and not f.name.endswith(BACKUPS_PERMANENTES)),
                     key=lambda f: f.name, reverse=True)   # o nome começa pela data: ordem do nome = ordem do tempo
    apagadas = []
    for f in avulsas[manter:]:
        try:
            f.unlink()
            apagadas.append(f)
        except OSError:
            pass   # em uso ou sem permissão: fica para a próxima
    return apagadas
