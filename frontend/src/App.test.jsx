import { beforeEach, describe, expect, it } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import AppRouter from './router'
import { mockClerkState, setMockClerk } from '@/test/clerk-mock'

function renderApp(initialEntries = ['/home']) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <AppRouter />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  window.localStorage.clear()
})

describe('Clarivo analytics app', () => {
  it('redirects / to /home and renders the home dashboard', async () => {
    renderApp(['/'])

    expect(
      await screen.findByRole('heading', { name: /Welcome back, Aarav/ }),
    ).toBeInTheDocument()
    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' })
    expect(within(sidebar).getByRole('link', { name: 'Home' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(screen.getByText('Recent activity')).toBeInTheDocument()
    expect(await screen.findByText('$128.5K')).toBeInTheDocument()
    expect(screen.getByText('Active Users')).toBeInTheDocument()
  })

  it('navigates to the dashboard and shows all charts', async () => {
    const user = userEvent.setup()
    renderApp()
    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' })

    await user.click(within(sidebar).getByRole('link', { name: 'Dashboard' }))

    expect(
      await screen.findByRole('heading', { name: 'Dashboard', level: 1 }),
    ).toBeInTheDocument()
    expect(within(sidebar).getByRole('link', { name: 'Dashboard' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(screen.getByText('Visitors & revenue')).toBeInTheDocument()
    expect(screen.getByText('Revenue by plan')).toBeInTheDocument()
    expect(screen.getByText('MRR trend')).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Time range' })).toBeInTheDocument()
  })

  it('filters, paginates, and resets history events', async () => {
    const user = userEvent.setup()
    renderApp(['/history'])

    expect(await screen.findByRole('heading', { name: 'History', level: 1 })).toBeInTheDocument()
    expect(screen.getByText('Page 1 of 4')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(screen.getByText('Page 2 of 4')).toBeInTheDocument()

    const search = screen.getByLabelText('Search events')
    await user.type(search, 'refund')
    expect(screen.getByText('Page 1 of 1')).toBeInTheDocument()
    expect(screen.getAllByText('Refunded')).toHaveLength(2)

    await user.clear(search)
    await user.type(search, 'no-such-event')
    expect(screen.getByText('No events found')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Reset filters' }))
    expect(screen.getByText('Page 1 of 4')).toBeInTheDocument()
  })

  it('validates and saves profile forms and toggles notification switches', async () => {
    const user = userEvent.setup()
    renderApp(['/profile'])

    expect(await screen.findByRole('heading', { name: 'Profile', level: 1 })).toBeInTheDocument()

    const nameInput = screen.getByLabelText('Full name')
    await user.clear(nameInput)
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByText('Name must be at least 2 characters.')).toBeInTheDocument()

    await user.type(nameInput, 'Maya Rao')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByText('Profile updated')).toBeInTheDocument()
    expect(mockClerkState.user.update).toHaveBeenCalledWith({
      firstName: 'Maya',
      lastName: 'Rao',
    })

    await user.click(screen.getByRole('tab', { name: 'Security' }))
    await user.click(screen.getByRole('button', { name: 'Update password' }))
    expect(await screen.findByText('Enter your current password.')).toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'Notifications' }))
    const switches = screen.getAllByRole('switch')
    expect(switches).toHaveLength(5)
    expect(switches[4]).toHaveAttribute('aria-checked', 'false')
    await user.click(switches[4])
    expect(switches[4]).toHaveAttribute('aria-checked', 'true')
  })

  it('renders the 404 page inside the shared layout', async () => {
    renderApp(['/missing-page'])

    expect(await screen.findByText('404')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to home' })).toBeInTheDocument()
    expect(within(screen.getByRole('navigation', { name: 'breadcrumb' })).getByText('Not Found')).toBeInTheDocument()
  })

  it('redirects signed-out visitors to the branded sign-in page', async () => {
    setMockClerk({ isSignedIn: false })
    renderApp(['/history'])

    expect(
      await screen.findByRole('heading', { name: 'Welcome to Clarivo !!' }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Email address')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Sign up instead.' })).toHaveAttribute(
      'href',
      '/sign-up',
    )
  })

  it('redirects signed-in users away from the public auth routes', async () => {
    renderApp(['/sign-in'])

    expect(
      await screen.findByRole('heading', { name: /Welcome back, Aarav/ }),
    ).toBeInTheDocument()
  })

  it('shows a full-page loading state while Clerk is initializing', () => {
    setMockClerk({ isLoaded: false })
    renderApp(['/home'])

    expect(screen.getByRole('status', { name: 'Loading' })).toBeInTheDocument()
    expect(screen.getByText('Loading Clarivo...')).toBeInTheDocument()
  })
})
