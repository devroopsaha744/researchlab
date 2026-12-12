"use client"

import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { useTheme } from "next-themes"
import { useState } from "react"
import {
  BookMarked, Compass, FlaskConical, FolderKanban, LayoutDashboard, LogOut, Menu, Moon, Network, ScrollText, Settings, Sun,
} from "lucide-react"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { authClient, clearApiToken } from "@/lib/auth/client"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { cn } from "@/lib/utils"

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/discover", label: "Discover Papers", icon: Compass },
  { href: "/library", label: "My Library", icon: BookMarked },
  { href: "/projects", label: "Research Projects", icon: FolderKanban },
  { href: "/literature", label: "Literature Review", icon: ScrollText, soon: true },
  { href: "/gaps", label: "Research Gap Explorer", icon: Network, soon: true },
  { href: "/assistant", label: "Research Assistant", icon: FlaskConical, soon: true },
]

function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2.5 px-2">
      <span className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground shadow-sm">
        <svg viewBox="0 0 24 24" className="size-4.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <path d="M9 3h6M10 3v6.5L4.8 18.2A1.8 1.8 0 0 0 6.3 21h11.4a1.8 1.8 0 0 0 1.5-2.8L14 9.5V3" />
          <path d="M7.5 15h9" />
        </svg>
      </span>
      <span className="font-serif text-[1.35rem] leading-none tracking-tight">ResearchLab</span>
    </Link>
  )
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname()
  return (
    <nav className="flex flex-col gap-0.5">
      {NAV.map(({ href, label, icon: Icon, soon }) => {
        const active = href === "/" ? pathname === "/" : pathname.startsWith(href)
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            className={cn(
              "group flex items-center gap-3 rounded-md px-2.5 py-2 text-sm transition-colors",
              active
                ? "bg-sidebar-accent font-medium text-sidebar-accent-foreground"
                : "text-sidebar-foreground/75 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
            )}
          >
            <Icon className={cn("size-4", active ? "text-primary" : "opacity-70")} />
            <span className="flex-1">{label}</span>
            {soon && <span className="rounded-full border px-1.5 text-[10px] uppercase tracking-wide text-muted-foreground">soon</span>}
          </Link>
        )
      })}
      <div className="my-2 h-px bg-sidebar-border" />
      <Link
        href="/settings"
        onClick={onNavigate}
        className={cn(
          "flex items-center gap-3 rounded-md px-2.5 py-2 text-sm transition-colors",
          pathname.startsWith("/settings")
            ? "bg-sidebar-accent font-medium"
            : "text-sidebar-foreground/75 hover:bg-sidebar-accent/60",
        )}
      >
        <Settings className="size-4 opacity-70" />
        Settings
      </Link>
    </nav>
  )
}

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme()
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label="Toggle theme"
      onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
    >
      <Sun className="hidden size-4 dark:block" />
      <Moon className="size-4 dark:hidden" />
    </Button>
  )
}

function initials(name?: string | null, email?: string | null) {
  const src = (name || email || "?").trim()
  const parts = src.split(/[\s@._-]+/).filter(Boolean)
  return ((parts[0]?.[0] || "?") + (parts[1]?.[0] || "")).toUpperCase()
}

export function AccountMenu({ compact = false }: { compact?: boolean }) {
  const { data: session, isPending } = authClient.useSession()
  const router = useRouter()
  const user = session?.user
  if (isPending) return <div className={cn("h-10 animate-pulse rounded-md bg-sidebar-accent/60", compact && "size-9")} />
  if (!user) return null

  async function signOut() {
    clearApiToken()
    await authClient.signOut()
    router.replace("/auth/sign-in")
    router.refresh()
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          className={cn(
            "flex w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-sidebar-accent/60",
            compact && "w-auto p-1",
          )}
          aria-label="Account"
        >
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary/15 text-xs font-semibold text-primary">
            {initials(user.name, user.email)}
          </span>
          {!compact && (
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{user.name || user.email.split("@")[0]}</span>
              <span className="block truncate text-xs text-muted-foreground">{user.email}</span>
            </span>
          )}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align={compact ? "end" : "start"} side={compact ? "bottom" : "top"} className="w-56">
        <DropdownMenuLabel className="font-normal">
          <span className="block truncate text-sm font-medium">{user.name}</span>
          <span className="block truncate text-xs text-muted-foreground">{user.email}</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={signOut}>
          <LogOut className="size-4" />
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false)
  const pathname = usePathname()
  // Sign-in and sign-up screens render full-bleed, without navigation.
  if (pathname.startsWith("/auth")) return <main className="min-h-dvh">{children}</main>
  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col border-r bg-sidebar px-3 py-5 lg:flex">
        <Logo />
        <div className="mt-8 flex-1">
          <NavLinks />
        </div>
        <div className="space-y-2 border-t border-sidebar-border pt-3">
          <AccountMenu />
          <div className="flex items-center justify-between px-2">
            <p className="text-xs text-muted-foreground">Phase 1–3 · v0.1</p>
            <ThemeToggle />
          </div>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b bg-background/85 px-4 py-3 backdrop-blur lg:hidden">
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon" aria-label="Open navigation">
                <Menu className="size-5" />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-72 bg-sidebar p-4">
              <SheetTitle className="sr-only">Navigation</SheetTitle>
              <Logo />
              <div className="mt-6">
                <NavLinks onNavigate={() => setOpen(false)} />
              </div>
            </SheetContent>
          </Sheet>
          <Logo />
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <AccountMenu compact />
          </div>
        </header>
        <main className="flex-1">{children}</main>
      </div>
    </div>
  )
}
