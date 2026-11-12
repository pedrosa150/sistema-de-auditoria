import { useQuery } from '@tanstack/react-query'
import { Link, useOutletContext } from 'react-router'
import { api, type CompetenciaResumo, type Contrato } from '../api'
import { brl, dataHora, ROTULO_STATUS } from '../formato'
import { Aviso, Carregando, Cartao, ESTADO_COMPETENCIA, Etiqueta } from '../ui'

export function Competencias() {
  const { contrato } = useOutletContext<{ contrato?: Contrato }>()
  const { data, isPending, error } = useQuery({
    queryKey: ['competencias', contrato?.id],
    queryFn: () => api.get<CompetenciaResumo[]>(`/api/contratos/${contrato!.id}/competencias`),
    enabled: !!contrato,
  })

  if (!contrato) {
    return <Aviso titulo="Nenhum contrato liberado">Peça ao administrador acesso a um contrato.</Aviso>
  }
  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="titulo text-[28px] font-semibold">Competências</h1>
        <p className="text-texto-2">{contrato.hospital} · {contrato.especialidade} · Contrato {contrato.numero}</p>
      </header>
      {isPending && <Carregando />}
      {error && <Aviso titulo="Não foi possível carregar" estado="erro">{error.message}</Aviso>}
      {data?.length === 0 && <Aviso titulo="Nenhuma competência importada ainda" />}
      <ul className="flex flex-col gap-3">
        {data?.map((c) => {
          const progresso = c.pacientes ? Math.round((c.conferidos / c.pacientes) * 100) : 0
          return (
            <li key={c.id}>
              <Link to={`/competencias/${c.id}`} className="pressionavel block rounded-2xl">
                <Cartao className="grid grid-cols-[1fr_auto] items-center gap-x-8 gap-y-3 p-5 hover:border-acento/40 md:grid-cols-[minmax(10rem,1fr)_repeat(3,auto)]">
                  <div className="flex flex-col gap-1">
                    <div className="flex items-center gap-2">
                      <span className="titulo text-lg font-semibold">Competência {c.rotulo}</span>
                      <Etiqueta estado={ESTADO_COMPETENCIA[c.status]}>{ROTULO_STATUS[c.status]}</Etiqueta>
                    </div>
                    <span className="text-xs text-texto-2">
                      {c.conferidos} de {c.pacientes} pacientes conferidos
                      {c.validada_em ? ` · validada em ${dataHora(c.validada_em)}` : ' · ainda não validada'}
                    </span>
                    <div className="mt-1 h-1.5 w-full max-w-64 overflow-hidden rounded-full bg-superficie-2"
                         role="progressbar" aria-valuenow={progresso} aria-valuemin={0} aria-valuemax={100}
                         aria-label="Pacientes conferidos">
                      <div className="h-full rounded-full bg-acento" style={{ width: `${progresso}%` }} />
                    </div>
                  </div>
                  <Coluna rotulo="Cobrado" valor={brl(c.cobrado)} />
                  <Coluna rotulo="Glosa decidida" valor={brl(c.glosa_decidida)}
                          classe={Number(c.glosa_decidida) ? 'text-erro' : 'text-texto-2'} />
                  <span className="hidden text-texto-2 md:block" aria-hidden>›</span>
                </Cartao>
              </Link>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

function Coluna({ rotulo, valor, classe }: { rotulo: string; valor: string; classe?: string }) {
  return (
    <div className="flex flex-col items-end">
      <span className="text-xs text-texto-2">{rotulo}</span>
      <span className={`num font-semibold ${classe ?? ''}`}>{valor}</span>
    </div>
  )
}
