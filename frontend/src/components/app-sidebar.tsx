import { useEffect } from 'react'
import { useClerk, useUser } from '@clerk/react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import {
  Bookmark,
  ChevronsUpDown,
  History,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  User,
} from 'lucide-react'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuItem,
  sidebarMenuButtonClassName,
  useSidebar,
} from '@/components/ui/sidebar'
import { cn, getInitials } from '@/lib/utils'

const navItems = [
  { title: 'Dashboard', to: '/dashboard', icon: LayoutDashboard },
  { title: 'Ask AI', to: '/ask', icon: MessageSquare },
  { title: 'History', to: '/history', icon: History },
  { title: 'Saved Queries', to: '/saved-queries', icon: Bookmark },
  { title: 'Profile', to: '/profile', icon: User },
]

export default function AppSidebar() {
  const { open, isMobile, setOpenMobile } = useSidebar()
  const location = useLocation()
  const navigate = useNavigate()
  const { user } = useUser()
  const { signOut } = useClerk()
  const showLabels = isMobile || open
  const collapsed = !isMobile && !open

  const displayName = user?.fullName?.trim() || user?.primaryEmailAddress?.emailAddress || 'Account'
  const displayEmail = user?.primaryEmailAddress?.emailAddress ?? ''

  useEffect(() => {
    setOpenMobile(false)
  }, [location.pathname, setOpenMobile])

  const handleSignOut = async () => {
    await signOut()
    navigate('/sign-in', { replace: true })
  }

  return (
    <Sidebar>
      <SidebarHeader
        className={cn(
          'border-b border-sidebar-border py-4',
          collapsed ? 'items-center px-2' : 'px-4',
        )}
      >
        <div className={cn('flex items-center gap-2.5', collapsed && 'justify-center')}>
          <img
            src="/images/clariva_logo.png"
            alt=""
            className="h-9 w-9 shrink-0 object-contain"
            aria-hidden="true"
          />
          {showLabels && (
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold tracking-tight text-sidebar-foreground">
                Clarivo
              </p>
              <p className="truncate text-[11px] text-muted-foreground">Analytics</p>
            </div>
          )}
        </div>
      </SidebarHeader>

      <SidebarContent className={cn('py-4', collapsed ? 'px-2' : 'px-3')}>
        <SidebarGroup>
          {showLabels && <SidebarGroupLabel>Menu</SidebarGroupLabel>}
          <SidebarGroupContent>
            <SidebarMenu>
              {navItems.map((item) => {
                const Icon = item.icon
                return (
                  <SidebarMenuItem key={item.title}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      title={!showLabels ? item.title : undefined}
                      aria-label={item.title}
                      className={({ isActive }) =>
                        sidebarMenuButtonClassName({ isActive, collapsed })
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      {showLabels && <span>{item.title}</span>}
                    </NavLink>
                  </SidebarMenuItem>
                )
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className={cn('border-t border-sidebar-border py-3', collapsed ? 'px-2' : 'px-4')}>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              title={!showLabels ? displayName : undefined}
              aria-label="Open account menu"
              className={cn(
                'flex w-full items-center gap-3 rounded-lg p-1.5 text-left transition-colors outline-none hover:bg-sidebar-accent/60 focus-visible:ring-2 focus-visible:ring-sidebar-ring',
                collapsed && 'justify-center',
              )}
            >
              <Avatar className="h-8 w-8 shrink-0">
                {user?.imageUrl && <AvatarImage src={user.imageUrl} alt={displayName} />}
                <AvatarFallback className="bg-sidebar-primary text-xs font-medium text-sidebar-primary-foreground">
                  {getInitials(displayName)}
                </AvatarFallback>
              </Avatar>
              {showLabels && (
                <>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-sidebar-foreground">
                      {displayName}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">{displayEmail}</p>
                  </div>
                  <ChevronsUpDown
                    className="h-4 w-4 shrink-0 text-muted-foreground"
                    aria-hidden="true"
                  />
                </>
              )}
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent side="top" align={collapsed ? 'center' : 'start'} className="w-60">
            <DropdownMenuLabel className="font-normal">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-foreground">{displayName}</p>
                {displayEmail && (
                  <p className="truncate text-xs text-muted-foreground">{displayEmail}</p>
                )}
              </div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => navigate('/profile')}>
              <User className="h-4 w-4" aria-hidden="true" />
              Profile
            </DropdownMenuItem>
            <DropdownMenuItem
              onSelect={() => {
                void handleSignOut()
              }}
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarFooter>
    </Sidebar>
  )
}
