"""Modelo de dados (plano geral 3.1) e cadastro do contrato a partir dos YAML (3.2)."""
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.orm.exc import StaleDataError

from app.auditoria.modelos import Atendimento, Decisao
from app.competencias.modelos import Competencia, EventoCompetencia
from app.contas.modelos import Usuario
from app.contratos import servico as contratos
from app.contratos.modelos import PrecoItem, RegraContrato, VersaoParametros

POR = "teste@modo.local"


def hueb(s):
    c = contratos.carregar_de_yaml(s, POR)
    s.commit()
    return c


def competencia(s, c, status="aberta"):
    comp = Competencia(contrato_id=c.id, mes=7, ano=2026, rotulo="07/2026", status=status, criado_por=POR)
    s.add(comp)
    s.flush()
    return comp


def test_migracao_volta_e_vai(servidor_pg):
    from alembic import command
    cfg = servidor_pg["alembic"]
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_hueb_carregado_com_valores_exatos(s):
    c = hueb(s)
    assert [p.valor_total for p in c.pacotes] == [Decimal("8459.84"), Decimal("7570.78"), Decimal("1213.11")]
    for p in c.pacotes:   # Σ itens × preço = valor do pacote, em Decimal, sem tolerância
        assert sum(i.qtd_prevista * i.precos[0].valor for i in p.itens) == p.valor_total
    assert len(c.documentos) == 17   # sem o relatório de internação e resumo de alta (cliente, 13/11/2026)
    regras = {r.regra: r for r in s.scalars(select(RegraContrato).where(RegraContrato.contrato_id == c.id))}
    # R00–R24 + R26 (unilateral), R27 (fora da competência) e R28 (nenhum lado), do contrato vascular; R29 (consulta
    # pré antes da autorização do SISREG, 26/11/2026); R30 (extra acima do previsto, revisão v6, N.1)
    assert len(regras) == 30 and regras["R02"].parametros == {"autorizacao_validade_dias": 90}
    assert regras["R15"].parametros == {"encaminhamento_consulta_dias": 15, "consulta_cirurgia_dias": 30}


def test_versao_so_muda_quando_o_retrato_muda(s):
    c = hueb(s)
    v1 = contratos.versao_atual(s, c.id)
    assert contratos.registrar_versao(s, c, "nada mudou", POR).id == v1.id
    preco = s.scalars(select(PrecoItem)).first()
    preco.valor = preco.valor + Decimal("0.01")
    v2 = contratos.registrar_versao(s, c, "reajuste", POR)
    assert (v2.numero, v2.assinatura != v1.assinatura) == (2, True)
    assert s.scalar(select(VersaoParametros.numero).order_by(VersaoParametros.numero.desc()).limit(1)) == 2


def test_contrato_duplicado_recusado(s):
    hueb(s)
    with pytest.raises(ValueError, match="já cadastrado"):
        contratos.carregar_de_yaml(s, POR)


@pytest.mark.parametrize("tabela,valor", [("usuario", "chefe"), ("competencia", "rascunho")])
def test_check_nativo_recusa_valor_invalido(s, tabela, valor):
    c = hueb(s)
    with pytest.raises(IntegrityError):
        if tabela == "usuario":
            s.add(Usuario(email="x@y.com", papel=valor, criado_por=POR))
            s.flush()
        else:
            competencia(s, c, status=valor)


def test_decisao_sobrestar_nao_existe_mais(s):
    c = hueb(s)
    comp = competencia(s, c)
    at = Atendimento(competencia_id=comp.id, pacote_id=c.pacotes[2].id, nome="FULANO")
    s.add(at)
    s.flush()
    s.add(Decisao(atendimento_id=at.id, chave_apontamento="R05|x|", regra="R05", decisao="sobrestar",
                  decidido_por=POR))
    with pytest.raises(IntegrityError):
        s.flush()


def test_competencia_fechada_e_imutavel_no_banco(s):
    c = hueb(s)
    comp = competencia(s, c)
    at = Atendimento(competencia_id=comp.id, pacote_id=c.pacotes[2].id, nome="FULANO",
                     valor_cobrado=Decimal("1213.11"))
    s.add(at)
    s.commit()
    s.execute(text("UPDATE competencia SET status='fechada' WHERE id=:i"), {"i": comp.id})
    s.commit()
    with pytest.raises(DBAPIError, match="fechada"):
        s.execute(text("UPDATE atendimento SET nome='OUTRO' WHERE id=:i"), {"i": at.id})
    s.rollback()
    with pytest.raises(DBAPIError, match="fechada"):
        s.execute(text("UPDATE competencia SET reclamacoes_ouvidoria=1 WHERE id=:i"), {"i": comp.id})
    s.rollback()
    # reabrir é permitido (o serviço exige o evento com justificativa)
    s.execute(text("UPDATE competencia SET status='em_analise' WHERE id=:i"), {"i": comp.id})
    s.execute(text("UPDATE atendimento SET nome='OUTRO' WHERE id=:i"), {"i": at.id})
    s.commit()


def test_reabertura_sem_justificativa_recusada(s):
    c = hueb(s)
    comp = competencia(s, c)
    s.add(EventoCompetencia(competencia_id=comp.id, tipo="reabertura", justificativa="  ", por=POR))
    with pytest.raises(IntegrityError):
        s.flush()


def test_historico_so_acrescenta(s):
    c = hueb(s)
    comp = competencia(s, c)
    s.add(EventoCompetencia(competencia_id=comp.id, tipo="importacao", por=POR))
    s.commit()
    with pytest.raises(DBAPIError, match="só aceita inclusão"):
        s.execute(text("UPDATE evento_competencia SET por='outro'"))
    s.rollback()


def test_edicao_simultanea_recusada(url_pg, s):
    """Dois usuários abrem o mesmo paciente; o segundo a salvar é recusado (versão por atendimento)."""
    c = hueb(s)
    comp = competencia(s, c)
    at = Atendimento(competencia_id=comp.id, pacote_id=c.pacotes[2].id, nome="FULANO")
    s.add(at)
    s.commit()
    motor = create_engine(url_pg)
    outra = sessionmaker(bind=motor, expire_on_commit=False)()
    a1, a2 = s.get(Atendimento, at.id), outra.get(Atendimento, at.id)
    a1.nome = "PELO AUDITOR 1"
    s.commit()
    a2.nome = "PELO AUDITOR 2"
    with pytest.raises(StaleDataError):
        outra.commit()
    outra.close()
    motor.dispose()
    s.expire_all()
    assert s.get(Atendimento, at.id).nome == "PELO AUDITOR 1"


# ------------------------------------------------------------------ revisão v3, 3.2: o modelo comporta o vascular
def _atendimento(s, c, comp):
    at = Atendimento(competencia_id=comp.id, pacote_id=c.pacotes[0].id, ordem=1, nome="PACIENTE FICTICIO",
                     valor_cobrado=c.pacotes[0].valor_total, status="conferido")
    s.add(at)
    s.flush()
    return at


def test_v3_3_2_carrega_qualquer_contrato_com_os_tipos_de_extra_dele(s):
    from nucleo.parametros import pasta_contrato
    v = contratos.carregar_de_yaml(s, POR, pasta_contrato("055052-2025"))
    h = hueb(s)
    assert v.numero == "055052/2025" and v.pasta_parametros == "055052-2025"
    assert v.tipos_extras == ["exame", "complicacao", "uti"]
    assert h.tipos_extras == ["tc", "usg", "complicacao", "uti"] and h.pasta_parametros == "055041-2025"


def test_v3_3_2_tipo_de_extra_vale_por_contrato(s):
    from app.auditoria.modelos import ItemExtra
    from nucleo.parametros import pasta_contrato
    v = contratos.carregar_de_yaml(s, POR, pasta_contrato("055052-2025"))
    at = _atendimento(s, v, competencia(s, v))
    s.add(ItemExtra(atendimento_id=at.id, tipo="exame", qtd=1, valor_cobrado=Decimal("50.00")))
    s.flush()                                                   # exame complementar: vale no vascular
    s.add(ItemExtra(atendimento_id=at.id, tipo="tc", qtd=1, valor_cobrado=Decimal("50.00")))
    with pytest.raises(DBAPIError, match="não é aceito"):
        s.flush()                                               # tomografia é do HUEB
    s.rollback()


def test_ginecologia_carrega_com_4_pacotes_e_diaria_extra(s):
    """Contrato 058167/2026 (docs/plano_contrato_ginecologia.md): 4 pacotes e a diária além de 48h como extra."""
    from app.auditoria.modelos import ItemExtra
    from nucleo.parametros import pasta_contrato
    g = contratos.carregar_de_yaml(s, POR, pasta_contrato("058167-2026"))
    assert g.numero == "058167/2026" and g.pasta_parametros == "058167-2026"
    assert g.tipos_extras == ["exame", "complicacao", "uti", "diaria"]
    assert sorted(p.valor_total for p in g.pacotes) == [Decimal("6181.26"), Decimal("6236.22"),
                                                        Decimal("7008.55"), Decimal("9068.33")]
    assert all(sum(i.qtd_prevista for i in p.itens) == 8 for p in g.pacotes)
    at = _atendimento(s, g, competencia(s, g))
    s.add(ItemExtra(atendimento_id=at.id, tipo="diaria", qtd=1, valor_cobrado=Decimal("300.00")))
    s.flush()


def test_otorrino_hueb_carrega_com_videoendoscopia_e_oci_como_extras(s):
    """Contrato 057933/2026 (docs/plano_contrato_otorrino_hueb.md): um pacote; vídeo e OCI pela tabela SIGTAP. As
    chaves novas do YAML (extras_por_sigtap, uma_prova_para_todas, so_com_cirurgia, imr_pacientes, relatorio) não
    atrapalham o carregador do web."""
    from app.auditoria.modelos import ItemExtra
    from nucleo.parametros import pasta_contrato
    o = contratos.carregar_de_yaml(s, POR, pasta_contrato("057933-2026"))
    assert o.numero == "057933/2026" and o.pasta_parametros == "057933-2026"
    assert o.hospital == "HOSPITAL HUEB LTDA" and o.valor_total_clausula == Decimal("6821351.86")
    assert o.tipos_extras == ["videoendoscopia", "oci", "exame", "complicacao", "uti", "diaria"]
    (pac,) = o.pacotes
    assert pac.valor_total == Decimal("7364.88") and pac.qtd_anual == 842
    assert sum(i.qtd_prevista for i in pac.itens) == 9
    at = _atendimento(s, o, competencia(s, o))
    s.add(ItemExtra(atendimento_id=at.id, tipo="videoendoscopia", qtd=1, valor_cobrado=Decimal("45.50")))
    s.flush()


def test_hueb_vascular_carrega_ao_lado_do_hc_ceilandia(s):
    """Contrato 055047/2025 (docs/plano_contrato_vascular_hueb.md): mesmo pacote do HC Ceilândia, contrato próprio."""
    from nucleo.parametros import pasta_contrato
    hc = contratos.carregar_de_yaml(s, POR, pasta_contrato("055052-2025"))
    v = contratos.carregar_de_yaml(s, POR, pasta_contrato("055047-2025"))
    assert v.numero == "055047/2025" and v.pasta_parametros == "055047-2025" and v.id != hc.id
    assert v.hospital == "HOSPITAL HUEB LTDA" and v.valor_total_clausula == Decimal("4400599.74")
    assert v.tipos_extras == ["exame", "complicacao", "uti"]
    (pac,) = v.pacotes
    assert pac.valor_total == Decimal("3442.81") and pac.qtd_anual == 1162


def test_lago_sul_vascular_carrega_como_contrato_proprio(s):
    """Contrato 055050/2025 (docs/plano_contrato_vascular_lagosul.md): mesmo pacote dos outros vasculares."""
    from nucleo.parametros import pasta_contrato
    v = contratos.carregar_de_yaml(s, POR, pasta_contrato("055050-2025"))
    assert v.numero == "055050/2025" and v.pasta_parametros == "055050-2025"
    assert v.hospital == "HOSPITAL LAGO SUL S/A" and v.valor_total_clausula == Decimal("2272254.60")
    (pac,) = v.pacotes
    assert pac.valor_total == Decimal("3442.81") and pac.qtd_anual == 600


def test_sao_mateus_vascular_carrega_como_contrato_proprio(s):
    """Contrato 055176/2025 (docs/plano_contrato_vascular_saomateus.md): mesmo pacote dos outros vasculares, ao lado
    dos outros contratos do São Mateus."""
    from nucleo.parametros import pasta_contrato
    cg = contratos.carregar_de_yaml(s, POR, pasta_contrato("055157-2025"))
    v = contratos.carregar_de_yaml(s, POR, pasta_contrato("055176-2025"))
    assert v.numero == "055176/2025" and v.pasta_parametros == "055176-2025" and v.id != cg.id
    assert v.hospital == cg.hospital == "HOSPITAL SÃO MATEUS" and v.valor_total_clausula == Decimal("1893545.50")
    (pac,) = v.pacotes
    assert pac.valor_total == Decimal("3442.81") and pac.qtd_anual == 500


def test_lago_sul_cabeca_pescoco_carrega_ao_lado_do_vascular(s):
    """Contrato 054990/2025 (docs/plano_contrato_cabeca_pescoco_lagosul.md): mesmo hospital do Lago Sul Vascular,
    contrato próprio; tireoidectomia total com 4 consultas e anatomopatológico."""
    from nucleo.parametros import pasta_contrato
    vas = contratos.carregar_de_yaml(s, POR, pasta_contrato("055050-2025"))
    c = contratos.carregar_de_yaml(s, POR, pasta_contrato("054990-2025"))
    assert c.numero == "054990/2025" and c.pasta_parametros == "054990-2025" and c.id != vas.id
    assert c.hospital == vas.hospital == "HOSPITAL LAGO SUL S/A" and c.valor_total_clausula == Decimal("1105500.00")
    assert c.tipos_extras == ["exame", "complicacao", "uti"]
    (pac,) = c.pacotes
    assert pac.valor_total == Decimal("7370.00") and pac.qtd_anual == 150
    assert sum(i.qtd_prevista * i.precos[0].valor for i in pac.itens) == pac.valor_total


def test_sao_mateus_cabeca_pescoco_carrega_com_total_e_parcial(s):
    """Contrato 055363/2025 (docs/plano_contrato_cabeca_pescoco_saomateus.md): 2 pacotes, anatomopatológico R$ 40,78."""
    from nucleo.parametros import pasta_contrato
    c = contratos.carregar_de_yaml(s, POR, pasta_contrato("055363-2025"))
    assert c.numero == "055363/2025" and c.hospital == "HOSPITAL SÃO MATEUS"
    assert c.valor_total_clausula == Decimal("2449859.97") and c.tipos_extras == ["exame", "complicacao", "uti"]
    assert sorted((p.valor_total, p.qtd_anual) for p in c.pacotes) == [(Decimal("5322.47"), 110),
                                                                       (Decimal("7370.78"), 245)]
    for p in c.pacotes:
        assert sum(i.qtd_prevista * i.precos[0].valor for i in p.itens) == p.valor_total


def test_sao_mateus_cirurgia_geral_carrega_com_4_pacotes_e_a_tela(s):
    """Contrato 055157/2025 (docs/plano_contrato_cirurgia_geral_saomateus.md): colecistectomia e 3 hernioplastias; a tela
    (OPME) é extra próprio do contrato, aceito no banco."""
    from app.auditoria.modelos import ItemExtra
    from nucleo.parametros import pasta_contrato
    c = contratos.carregar_de_yaml(s, POR, pasta_contrato("055157-2025"))
    assert c.numero == "055157/2025" and c.valor_total_clausula == Decimal("8218155.00")
    assert c.tipos_extras == ["opme", "exame", "complicacao", "uti"]
    assert sorted((p.valor_total, p.qtd_anual) for p in c.pacotes) == [
        (Decimal("4330.00"), 300), (Decimal("5630.00"), 120), (Decimal("6975.00"), 220), (Decimal("7923.90"), 500)]
    for p in c.pacotes:
        assert sum(i.qtd_prevista * i.precos[0].valor for i in p.itens) == p.valor_total
    at = _atendimento(s, c, competencia(s, c))
    s.add(ItemExtra(atendimento_id=at.id, tipo="opme", qtd=2, valor_cobrado=Decimal("250.00")))
    s.flush()


def test_lago_sul_cirurgia_geral_carrega_so_a_colecistectomia(s):
    """Contrato 055569/2026 (docs/plano_contrato_cirurgia_geral_lagosul.md): o pacote da colecistectomia do mesmo
    edital do São Mateus, sem tela (OPME)."""
    from nucleo.parametros import pasta_contrato
    c = contratos.carregar_de_yaml(s, POR, pasta_contrato("055569-2026"))
    assert c.numero == "055569/2026" and c.valor_total_clausula == Decimal("1603797.36")
    assert c.tipos_extras == ["exame", "complicacao", "uti"]
    assert [(p.valor_total, p.qtd_anual) for p in c.pacotes] == [(Decimal("7923.90"), 184)]
    p = c.pacotes[0]
    assert sum(i.qtd_prevista * i.precos[0].valor for i in p.itens) == p.valor_total
    assert {i.precos[0].inicio for i in p.itens} == {date(2026, 3, 4)}


def test_hc_cirurgia_geral_carrega_com_4_pacotes_e_a_tela(s):
    """Contrato 055147/2025 (docs/plano_contrato_cirurgia_geral_hc.md): os 4 pacotes do São Mateus, com outras
    quantidades e preços desde 21/08/2025; a tela (OPME) é extra aceito no banco."""
    from app.auditoria.modelos import ItemExtra
    from nucleo.parametros import pasta_contrato
    c = contratos.carregar_de_yaml(s, POR, pasta_contrato("055147-2025"))
    assert c.numero == "055147/2025" and c.valor_total_clausula == Decimal("2334477.86")
    assert c.tipos_extras == ["opme", "exame", "complicacao", "uti"]
    assert sorted((p.valor_total, p.qtd_anual) for p in c.pacotes) == [
        (Decimal("4330.00"), 60), (Decimal("5630.00"), 26), (Decimal("6975.00"), 37), (Decimal("7923.90"), 184)]
    for p in c.pacotes:
        assert sum(i.qtd_prevista * i.precos[0].valor for i in p.itens) == p.valor_total
        assert {i.precos[0].inicio for i in p.itens} == {date(2025, 8, 21)}
    at = _atendimento(s, c, competencia(s, c))
    s.add(ItemExtra(atendimento_id=at.id, tipo="opme", qtd=1, valor_cobrado=Decimal("102.00")))
    s.flush()


def test_hueb_cirurgia_geral_carrega_com_4_pacotes(s):
    """Contrato 055148/2025 (docs/plano_contrato_cirurgia_geral_hueb.md): os 4 pacotes do HC, com 183 colecistectomias;
    a drenagem de hematoma entra como extra de complicação com SIGTAP."""
    from app.auditoria.modelos import ItemExtra
    from nucleo.parametros import pasta_contrato
    c = contratos.carregar_de_yaml(s, POR, pasta_contrato("055148-2025"))
    assert c.numero == "055148/2025" and c.valor_total_clausula == Decimal("2325761.57")
    assert c.tipos_extras == ["opme", "exame", "complicacao", "uti"]
    assert sorted((p.valor_total, p.qtd_anual) for p in c.pacotes) == [
        (Decimal("4330.00"), 60), (Decimal("5630.00"), 26), (Decimal("6975.00"), 37), (Decimal("7923.90"), 183)]
    at = _atendimento(s, c, competencia(s, c))
    s.add(ItemExtra(atendimento_id=at.id, tipo="complicacao", sigtap="04.07.04.003-0", qtd=1,
                    valor_cobrado=Decimal("437.83")))
    s.flush()


def test_v3_3_2_lado_operado_em_coluna_propria(s):
    from nucleo.parametros import pasta_contrato
    v = contratos.carregar_de_yaml(s, POR, pasta_contrato("055052-2025"))
    at = _atendimento(s, v, competencia(s, v))
    at.lateralidade = "direita"
    s.flush()
    at.lateralidade = "meia perna"
    with pytest.raises(IntegrityError):
        s.flush()
    s.rollback()


# ------------------------------------------------------------------ revisão v6, 2.1 e 2.2: regras como no núcleo
def _pastas():
    from app.contratos.servico import PASTA_YAML
    return sorted(p for p in PASTA_YAML.parent.glob("*") if (p / "contrato.yaml").exists())   # parametros/contratos


def test_v6_2_todos_os_contratos_carregam_com_as_regras_do_nucleo(s):
    from nucleo.parametros import carregar
    pastas = _pastas()
    assert len(pastas) >= 8
    for pasta in pastas:
        c = contratos.carregar_de_yaml(s, POR, pasta)
        s.flush()
        p = carregar(pasta.name)
        regras = {r.regra: r for r in s.scalars(select(RegraContrato).where(RegraContrato.contrato_id == c.id))}
        ligadas = {k for k, r in regras.items() if r.ativa}
        assert ligadas == {k for k in regras if p.regra_ligada(k) or k in ("R00", "R22")}, pasta.name
        r13 = regras["R13"].parametros.get("prazos_consulta_pos", {})
        assert set(r13) == {str(pac.id) for pac in p.pacotes.values() if pac.prazos_consulta_pos}, pasta.name
        assert "vasectomia_consulta_pos_dias" not in regras["R13"].parametros
    s.rollback()


def test_v6_2_imr3_da_ginecologia_pelas_consultas_pos(s):
    from app.contratos.modelos import IndicadorContrato
    pasta = next(p for p in _pastas() if p.name == "058167-2026")
    c = contratos.carregar_de_yaml(s, POR, pasta)
    s.flush()
    ids = [i.indicador for i in s.scalars(select(IndicadorContrato).where(IndicadorContrato.contrato_id == c.id)
                                          .order_by(IndicadorContrato.ordem))]
    assert "imr3_consultas_pos" in ids and "imr3_itens_executados" not in ids
    s.rollback()


def test_v6_2_migracao_acerta_contrato_carregado_do_jeito_antigo(servidor_pg, url_pg):
    from alembic import command
    from alembic.config import Config
    cfg = Config(servidor_pg["alembic"].config_file_name)
    cfg.set_main_option("script_location", servidor_pg["alembic"].get_main_option("script_location"))
    cfg.attributes["url"] = url_pg
    motor = create_engine(url_pg, future=True)
    sessao = sessionmaker(bind=motor, expire_on_commit=False)()
    pasta = next(p for p in _pastas() if p.name == "058167-2026")
    c = contratos.carregar_de_yaml(sessao, POR, pasta)
    sessao.commit()
    command.downgrade(cfg, "0002")
    with motor.begin() as conn:   # como era antes: tudo ativo, R13 antigo
        conn.execute(text("UPDATE regra_contrato SET ativa = true, parametros = '{}'::jsonb WHERE contrato_id = :c"),
                     {"c": c.id})
        conn.execute(text("UPDATE regra_contrato SET parametros = '{\"vasectomia_consulta_pos_dias\": 15}'::jsonb"
                          " WHERE contrato_id = :c AND regra = 'R13'"), {"c": c.id})
    command.upgrade(cfg, "head")
    with motor.connect() as conn:
        ativas = dict(conn.execute(text("SELECT regra, ativa FROM regra_contrato WHERE contrato_id = :c"),
                                   {"c": c.id}).fetchall())
        r13 = conn.execute(text("SELECT parametros FROM regra_contrato WHERE contrato_id = :c AND regra = 'R13'"),
                           {"c": c.id}).scalar()
        n_r30 = conn.execute(text("SELECT count(*) FROM regra_contrato WHERE contrato_id = :c AND regra = 'R30'"),
                             {"c": c.id}).scalar()
    assert ativas["R09"] is False and ativas["R26"] is False and ativas["R05"] is True and ativas["R00"] is True
    assert "prazos_consulta_pos" in r13 and n_r30 == 1
    sessao.close()
    motor.dispose()
