import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { api, type Fechamento as Dados } from '../api'
import { brl, dataHora, percentual, ROTULO_STATUS } from '../formato'
import { Aviso, Carregando, Cartao, ESTADO_COMPETENCIA, Etiqueta, Valor } from '../ui'

const TIPO_EVENTO: Record<string, string> = {
  importacao: 'Importada', validacao: 'Validada', fechamento: 'Fechada', reabertura: 'Reaberta',
}

export function Fechamento() {
  const { id } = useParams()
  const { data: f, isPending, error } = useQuery({
    queryKey: ['fechamento', id],
    queryFn: () => api.get<Dados>(`/api/competencias/${id}/fechamento`),
  })
  if (isPending) return <Carregando texto="Calculando o fechamento…" />
  if (error || !f) return <Aviso titulo="Não foi possível carregar" estado="erro">{error?.message}</Aviso>

  const t = f.totais
  const status = f.competencia.status as keyof typeof ESTADO_COMPETENCIA
  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Caminho" className="text-sm text-texto-2">
        <Link to="/" className="hover:text-texto">Competências</Link> <span aria-hidden>›</span> {f.competencia.rotulo}
      </nav>
      <header className="flex flex-wrap items-center gap-3">
        <h1 className="titulo text-[28px] font-semibold">Fechamento {f.competencia.rotulo}</h1>
        <Etiqueta estado={ESTADO_COMPETENCIA[status]}>{ROTULO_STATUS[status]}</Etiqueta>
      </header>

      {f.pendencias.length > 0 ? (
        <Aviso titulo="A competência ainda não pode ser fechada">
          <ul className="list-disc pl-5">{f.pendencias.map((p) => <li key={p}>{p}</li>)}</ul>
        </Aviso>
      ) : (
        <Aviso titulo="Tudo decidido" estado="ok">
          A saída de análise e a GACAC aprovam o mesmo valor: {brl(t.aprovado)}.
        </Aviso>
      )}

      <Cartao className="grid grid-cols-2 divide-borda/60 md:grid-cols-5 md:divide-x">
        <Valor rotulo="Cobrado" valor={brl(t.cobrado)} detalhe={`${t.pacientes} pacientes`} />
        <Valor rotulo="Glosado" valor={brl(t.glosado)} estado={Number(t.glosado) ? 'erro' : undefined}
               detalhe={Number(t.glosa_pendente) ? `+ ${brl(t.glosa_pendente)} aguardando decisão` : 'decidido pelo auditor'} />
        <Valor rotulo="Aprovado" valor={brl(t.aprovado)} detalhe="antes do IMR" />
        <Valor rotulo={`Desconto IMR (${percentual(f.imr.percentual)})`} valor={brl(f.imr.desconto)}
               estado={Number(f.imr.desconto) ? 'alerta' : undefined} />
        <Valor rotulo="A pagar" valor={brl(f.imr.a_pagar)} estado="ok" detalhe="aprovado − desconto" />
      </Cartao>

      <section className="flex flex-col gap-3">
        <h2 className="titulo text-lg font-semibold">IMR — cl. 7.1.3</h2>
        <Cartao className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-texto-2">
              <tr className="border-b border-borda/60">
                <th className="px-4 py-2.5 font-medium">Indicador</th>
                <th className="px-4 py-2.5 font-medium text-right">Resultado</th>
                <th className="px-4 py-2.5 font-medium">Meta</th>
                <th className="px-4 py-2.5 font-medium">Situação</th>
                <th className="px-4 py-2.5 font-medium text-right">Desconto</th>
              </tr>
            </thead>
            <tbody>
              {f.imr.indicadores.map((i) => (
                <tr key={i.id} className="border-b border-borda/40 last:border-0 align-top">
                  <td className="px-4 py-3">
                    <p>{i.id}. {i.nome}</p>
                    <p className="text-xs text-texto-2">{i.memoria}</p>
                  </td>
                  <td className="num px-4 py-3 text-right whitespace-nowrap">
                    {Number(i.resultado).toLocaleString('pt-BR', { maximumFractionDigits: 2 })} {i.unidade}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">{i.meta}</td>
                  <td className="px-4 py-3">
                    <Etiqueta estado={i.conforme ? 'ok' : 'alerta'}>{i.conforme ? 'Conforme' : 'Fora da meta'}</Etiqueta>
                  </td>
                  <td className="num px-4 py-3 text-right">{percentual(i.desconto)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Cartao>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="titulo text-lg font-semibold">Pacientes</h2>
        <Cartao className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-texto-2">
              <tr className="border-b border-borda/60">
                <th className="px-4 py-2.5 font-medium">Nº</th>
                <th className="px-4 py-2.5 font-medium">Paciente</th>
                <th className="px-4 py-2.5 font-medium">Situação</th>
                <th className="px-4 py-2.5 font-medium text-right">Itens</th>
                <th className="px-4 py-2.5 font-medium text-right">Cobrado</th>
                <th className="px-4 py-2.5 font-medium text-right">Glosa</th>
                <th className="px-4 py-2.5 font-medium text-right">Aprovado</th>
              </tr>
            </thead>
            <tbody>
              {f.pacientes.map((p) => (
                <tr key={p.id} className="border-b border-borda/40 last:border-0">
                  <td className="num px-4 py-2.5 text-texto-2">{p.ordem}</td>
                  <td className="px-4 py-2.5">
                    <p className="font-medium">{p.nome}</p>
                    <p className="text-xs text-texto-2">{p.pacote}</p>
                  </td>
                  <td className="px-4 py-2.5">
                    {p.pendentes > 0
                      ? <Etiqueta estado="alerta">{p.pendentes} sem decisão</Etiqueta>
                      : <Etiqueta>{ROTULO_STATUS[p.status] ?? p.status}</Etiqueta>}
                  </td>
                  <td className="num px-4 py-2.5 text-right">{p.itens}</td>
                  <td className="num px-4 py-2.5 text-right">{brl(p.cobrado)}</td>
                  <td className={`num px-4 py-2.5 text-right ${Number(p.glosa) ? 'text-erro' : 'text-texto-2'}`}>{brl(p.glosa)}</td>
                  <td className="num px-4 py-2.5 text-right font-medium">{brl(p.aprovado)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Cartao>
      </section>

      {f.eventos.length > 0 && (
        <section className="flex flex-col gap-2 text-sm text-texto-2">
          <h2 className="titulo text-lg font-semibold text-texto">Histórico</h2>
          <ul className="flex flex-col gap-1">
            {f.eventos.map((e, n) => (
              <li key={n}>
                {dataHora(e.em)} · {TIPO_EVENTO[e.tipo] ?? e.tipo} por {e.por}
                {e.justificativa ? ` · ${e.justificativa}` : ''}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
