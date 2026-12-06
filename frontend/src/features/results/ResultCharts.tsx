import { useMemo, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, Rectangle, ResponsiveContainer,
  type BarShapeProps,
  Tooltip, XAxis, YAxis,
} from 'recharts'

import type { RoomResults } from '../../api/results'
import { prepareCharts } from './chartData'
import { answerStatus } from './presentation'

function questionLabel(value: unknown) {
  return typeof value === 'string' || typeof value === 'number' ? `Вопрос ${value}` : 'Вопрос'
}

export default function ResultCharts({ results }: { results: RoomResults }) {
  const [selection, setSelection] = useState('top')
  const { players, rounds } = useMemo(() => {
    const ids = selection === 'all' ? undefined
      : new Set(selection === 'top'
        ? results.leaderboard.slice(0, 5).map((entry) => entry.user.id)
        : [selection])
    return prepareCharts(results, ids)
  }, [results, selection])
  if (rounds.length === 0 || players.length === 0) return null
  const minBarWidth = Math.max(360, 48 + rounds.length * Math.max(42, players.length * 12 + 12))
  const minLineWidth = Math.max(360, 48 + rounds.length * 32)
  const tooltipStyle = { maxHeight: 224, overflow: 'auto', zIndex: 2 }
  const scores = rounds.map(({ question, score }) => ({ question, ...score }))
  const times = rounds.map(({ question, time }) => ({ question, ...time }))
  const legend = Object.entries(answerStatus).filter(([status]) => status !== 'no_answer')

  return (
    <section className="space-y-6">
      <label className="flex flex-wrap items-center gap-2 font-medium">
        Игроки на графиках
        <select className="max-w-full rounded border border-slate-400 bg-white px-3 py-2"
          value={selection} onChange={(event) => {
            setSelection(event.target.value)
          }}>
          <option value="top">Лидеры (до 5 игроков)</option>
          <option value="all">Все игроки</option>
          {results.leaderboard.map(({ rank, user }) => (
            <option key={user.id} value={user.id}>{rank}. {user.display_name}</option>
          ))}
        </select>
      </label>
      <figure className="space-y-2 rounded-lg border border-slate-300 bg-white p-3 sm:p-5">
        <figcaption className="text-lg font-semibold">Ход игры</figcaption>
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Накопленные очки по вопросам">
          <div style={{ minWidth: minLineWidth }}>
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={scores} accessibilityLayer>
                <CartesianGrid stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="question" minTickGap={20} label={{ value: 'Вопрос', position: 'insideBottom', offset: -3 }} height={42} />
                <YAxis allowDecimals={false} width={60} />
                <Tooltip labelFormatter={questionLabel} wrapperStyle={tooltipStyle} />
                {players.map((player) => (
                  <Line key={player.id} type="linear" dataKey={player.key} name={player.name}
                    stroke={player.color} strokeWidth={2} dot={rounds.length === 1}
                    isAnimationActive={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
        <ul className="flex max-h-24 flex-wrap gap-x-4 gap-y-1 overflow-y-auto text-sm">
          {players.map((player) => (
            <li key={player.id} className="flex min-w-0 items-center gap-2 break-all">
              <span className="size-3 shrink-0 rounded-sm" style={{ backgroundColor: player.color }} />
              {player.name}
            </li>
          ))}
        </ul>
      </figure>
      <figure className="space-y-2 rounded-lg border border-slate-300 bg-white p-3 sm:p-5">
        <figcaption className="text-lg font-semibold">Время ответа</figcaption>
        {rounds.some(({ time }) => Object.values(time).some((value) => value !== null)) ? (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Время ответа в секундах по вопросам">
            <div style={{ minWidth: minBarWidth }}>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={times} accessibilityLayer>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="question" minTickGap={25} label={{ value: 'Вопрос', position: 'insideBottom', offset: -3 }} height={42} />
                  <YAxis unit=" с" width={60} />
                  <Tooltip shared={false} labelFormatter={questionLabel}
                    formatter={(value) => `${Number(value).toLocaleString('ru-RU')} с`}
                    wrapperStyle={tooltipStyle} />
                  {players.map((player) => (
                    <Bar key={player.id} dataKey={player.key} name={player.name}
                      maxBarSize={24} isAnimationActive={false}
                      shape={({ x, y, width, height, originalDataIndex }: BarShapeProps) => {
                        const status = rounds[originalDataIndex]?.statuses[player.key] ?? 'no_answer'
                        return <Rectangle x={x} y={y} width={width} height={height} fill={answerStatus[status].color} />
                      }} />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : <p className="text-slate-700">У выбранных игроков нет ответов.</p>}
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
          {legend.map(([key, status]) => (
            <li key={key} className="flex items-center gap-2">
              <span className="size-3 rounded-sm" style={{ backgroundColor: status.color }} />
              {status.label}
            </li>
          ))}
        </ul>
      </figure>
    </section>
  )
}
