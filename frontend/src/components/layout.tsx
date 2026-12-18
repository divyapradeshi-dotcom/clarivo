import { Link, Outlet, useLocation } from 'react-router-dom'
import AppSidebar from '@/components/app-sidebar'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb'
import { Separator } from '@/components/ui/separator'
import { SidebarInset, SidebarProvider, SidebarTrigger } from '@/components/ui/sidebar'

const pageTitles: Record<string, string> = {
  '/home': 'Home',
  '/history': 'History',
  '/dashboard': 'Dashboard',
  '/profile': 'Profile',
  '/ask': 'Ask AI',
}

export default function Layout() {
  const { pathname } = useLocation()
  const currentTitle = pageTitles[pathname] ?? 'Not Found'
  const isFullHeightPage =
    pathname === '/ask' ||
    pathname === '/history' ||
    pathname === '/profile' ||
    pathname === '/dashboard' ||
    pathname === '/saved-queries'

  return (
    <SidebarProvider>
      <AppSidebar />
      <SidebarInset className="min-h-0">
        {!isFullHeightPage && (
          <header className="flex h-14 shrink-0 items-center gap-2 border-b border-border bg-card px-4 sm:px-6">
            <SidebarTrigger className="-ml-1" />
            <Separator orientation="vertical" className="mr-1 h-4" />
            <Breadcrumb>
              <BreadcrumbList>
                <BreadcrumbItem className="hidden sm:inline-flex">
                  <BreadcrumbLink asChild>
                    <Link to="/home">Clarivo</Link>
                  </BreadcrumbLink>
                </BreadcrumbItem>
                <BreadcrumbSeparator className="hidden sm:block" />
                <BreadcrumbItem>
                  <BreadcrumbPage>{currentTitle}</BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>
          </header>
        )}
        <main
          className={
            isFullHeightPage
              ? 'flex min-h-0 flex-1 flex-col overflow-hidden'
              : 'min-h-0 flex-1 overflow-y-auto'
          }
        >
          {isFullHeightPage ? (
            <Outlet />
          ) : (
            <div className="mx-auto w-full max-w-7xl p-4 sm:p-6 lg:p-8">
              <Outlet />
            </div>
          )}
        </main>
      </SidebarInset>
    </SidebarProvider>
  )
}
