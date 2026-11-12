"""Importa todos os modelos (Alembic e create_all enxergam a mesma metadata)."""
from app.auditoria.modelos import (Apontamento, Atendimento, Decisao, DecisaoHistorico, ItemCobrado,  # noqa: F401
                                   ItemExtra, VerificacaoDocumento)
from app.competencias.modelos import Competencia, EventoCompetencia, PrecoAplicado  # noqa: F401
from app.contas.modelos import Registro, Usuario, UsuarioContrato  # noqa: F401
from app.contratos.modelos import (Contrato, DocumentoTipo, Frase, IndicadorContrato, ItemForaDoPacote,  # noqa: F401
                                   ItemPacote, Pacote, PrecoItem, RegraContrato, VersaoParametros)
from app.db import Base  # noqa: F401
