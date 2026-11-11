import { cva, type VariantProps } from 'class-variance-authority'
import clsx from 'clsx'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

const botao = cva(
  'pressionavel inline-flex items-center justify-center gap-2 rounded-full font-medium select-none ' +
    'disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer',
  {
    variants: {
      tipo: {
        principal: 'bg-acento text-white hover:bg-acento-forte',
        secundario: 'bg-superficie-2 text-texto hover:bg-borda',
        perigo: 'bg-erro-suave text-erro hover:bg-erro hover:text-white',
        discreto: 'text-acento hover:bg-acento-suave',
      },
      tamanho: { normal: 'h-10 px-5 text-[15px]', pequeno: 'h-8 px-3.5 text-sm' },
    },
    defaultVariants: { tipo: 'principal', tamanho: 'normal' },
  },
)

export function Botao({
  tipo,
  tamanho,
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof botao>) {
  return <button type="button" className={clsx(botao({ tipo, tamanho }), className)} {...props} />
}

export function Cartao({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section className={clsx('rounded-2xl bg-superficie border border-borda/60 shadow-[0_1px_2px_rgb(0_0_0/0.04)]', className)}>
      {children}
    </section>
  )
}

const etiqueta = cva('inline-flex items-center rounded-full px-2.5 h-6 text-xs font-medium whitespace-nowrap', {
  variants: {
    estado: {
      neutro: 'bg-superficie-2 text-texto-2',
      acento: 'bg-acento-suave text-acento',
      ok: 'bg-ok-suave text-ok',
      alerta: 'bg-alerta-suave text-alerta',
      erro: 'bg-erro-suave text-erro',
    },
  },
  defaultVariants: { estado: 'neutro' },
})

export function Etiqueta({ children, estado }: { children: ReactNode } & VariantProps<typeof etiqueta>) {
  return <span className={etiqueta({ estado })}>{children}</span>
}

export const ESTADO_COMPETENCIA = { aberta: 'acento', em_analise: 'alerta', fechada: 'ok' } as const

/** Valor em destaque (totais): o número vem primeiro, legível, sem animação. */
export function Valor({ rotulo, valor, detalhe, estado }: {
  rotulo: string
  valor: string
  detalhe?: string
  estado?: 'ok' | 'erro' | 'alerta'
}) {
  return (
    <div className="flex flex-col gap-1 p-4">
      <span className="text-[13px] text-texto-2">{rotulo}</span>
      <span className={clsx('num text-[22px] font-semibold titulo', {
        'text-ok': estado === 'ok', 'text-erro': estado === 'erro', 'text-alerta': estado === 'alerta',
      })}>
        {valor}
      </span>
      {detalhe && <span className="text-xs text-texto-2">{detalhe}</span>}
    </div>
  )
}

export function Carregando({ texto = 'Carregando…' }: { texto?: string }) {
  return <p role="status" className="py-16 text-center text-texto-2">{texto}</p>
}

export function Aviso({ titulo, children, estado = 'alerta' }: {
  titulo: string
  children?: ReactNode
  estado?: 'alerta' | 'erro' | 'ok'
}) {
  return (
    <div
      role={estado === 'erro' ? 'alert' : 'status'}
      className={clsx('rounded-xl px-4 py-3 text-sm', {
        'bg-alerta-suave text-alerta': estado === 'alerta',
        'bg-erro-suave text-erro': estado === 'erro',
        'bg-ok-suave text-ok': estado === 'ok',
      })}
    >
      <p className="font-semibold">{titulo}</p>
      {children && <div className="mt-1 text-texto">{children}</div>}
    </div>
  )
}
