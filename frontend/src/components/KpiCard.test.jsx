import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import KpiCard from './KpiCard'

describe('KpiCard', () => {
  it('renders a currency KPI with a formatted value and exact title', () => {
    const { container } = render(
      <KpiCard label="Total Revenue" value={13591643.7} unit="currency" />,
    )

    expect(screen.getByText('Total Revenue')).toBeInTheDocument()
    expect(screen.getByText('13,591,643.70')).toBeInTheDocument()
    expect(screen.getByText('currency')).toBeInTheDocument()
    expect(screen.getByTitle('13591643.7')).toHaveTextContent('13,591,643.70')
    expect(container.querySelector('.text-3xl, .sm\\:text-4xl')).not.toBeNull()
  })

  it('renders percent KPIs with a percent sign', () => {
    render(<KpiCard label="Conversion Rate" value={12.5} unit="%" />)

    expect(screen.getByText('12.5%')).toBeInTheDocument()
    expect(screen.getByTitle('12.5')).toBeInTheDocument()
  })

  it('renders count KPIs and unit labels', () => {
    render(<KpiCard label="Orders" value={1234} unit="count" />)

    expect(screen.getByText('1,234')).toBeInTheDocument()
    expect(screen.getByText('count')).toBeInTheDocument()
  })

  it('renders a dash when a KPI value is missing', () => {
    const { container } = render(<KpiCard label="Profit" value={null} unit="currency" />)

    expect(screen.getByText('Profit')).toBeInTheDocument()
    expect(screen.getByText('—')).toBeInTheDocument()
    expect(screen.getByText('—')).not.toHaveAttribute('title')
    expect(container.textContent).not.toContain('null')
  })
})
