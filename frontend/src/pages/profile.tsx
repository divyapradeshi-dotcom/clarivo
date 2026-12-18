import { useRef, useState, type ChangeEvent } from 'react'
import { useClerk, useUser } from '@clerk/react'
import { useNavigate } from 'react-router-dom'
import {
  Bookmark,
  Camera,
  Database,
  LogOut,
  MessageSquare,
  Upload,
} from 'lucide-react'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { getInitials } from '@/lib/utils'

export default function ProfilePage() {
  const { user } = useUser()
  const { signOut } = useClerk()
  const navigate = useNavigate()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [avatarPreview, setAvatarPreview] = useState<string | null>(null)
  const [signOutOpen, setSignOutOpen] = useState(false)

  const fullName =
    user?.fullName?.trim() || user?.primaryEmailAddress?.emailAddress?.split('@')[0] || 'Alex Rivera'
  const email = user?.primaryEmailAddress?.emailAddress || 'alex@clariva.io'

  const handleAvatarChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === 'string') setAvatarPreview(reader.result)
    }
    reader.readAsDataURL(file)
  }

  const handleSignOut = async () => {
    setSignOutOpen(false)
    try {
      await signOut()
      navigate('/sign-in', { replace: true })
    } catch {
      navigate('/sign-in', { replace: true })
    }
  }

  return (
    <div className="h-full min-h-0 overflow-y-auto bg-[#f8fafc]">
      <div className="mx-auto w-full max-w-4xl space-y-6 px-4 py-7 sm:px-6 lg:px-8 sm:py-9 pb-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1e293b] sm:text-3xl">
            Your Profile !!
          </h1>
          <p className="mt-1 text-sm text-[#64748b] sm:text-[15px]">
            Your account details and quick stats in one clean spot.
          </p>
        </div>

        <section className="rounded-2xl border border-[#e2e8f0] bg-white p-6 shadow-xs sm:p-8">
          <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-center">
            <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
              <div className="relative h-20 w-20 shrink-0">
                <Avatar className="h-20 w-20 border border-[#005F85]/20 ring-4 ring-[#e6f2f6]">
                  {(avatarPreview || user?.imageUrl) && (
                    <AvatarImage src={avatarPreview || user?.imageUrl} alt={fullName} />
                  )}
                  <AvatarFallback className="bg-[#e6f2f6] text-xl font-bold text-[#005F85]">
                    {getInitials(fullName)}
                  </AvatarFallback>
                </Avatar>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="absolute -bottom-1 -right-1 flex h-8 w-8 items-center justify-center rounded-full border-2 border-white bg-[#005F85] text-white shadow-sm transition-colors hover:bg-[#004D6B]"
                  title="Upload photo"
                  aria-label="Upload profile photo"
                >
                  <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  onChange={handleAvatarChange}
                  className="hidden"
                  aria-label="Choose profile photo"
                />
              </div>

              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h2 className="text-xl font-bold text-[#1e293b]">{fullName}</h2>
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                    Active Member
                  </span>
                </div>
                <p className="text-sm text-[#64748b]">{email}</p>
              </div>
            </div>

            <Button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="h-10 self-start rounded-xl bg-[#005F85] px-4 text-sm font-semibold shadow-sm hover:bg-[#004D6B] sm:self-center"
            >
              <Upload className="h-4 w-4" aria-hidden="true" />
              Change Photo
            </Button>
          </div>
        </section>

        <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="flex items-center gap-4 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#e6f2f6] text-[#005F85]">
              <MessageSquare className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-2xl font-bold leading-tight text-[#1e293b]">148</p>
              <p className="mt-0.5 text-xs font-medium text-[#64748b]">Questions Asked</p>
            </div>
          </div>

          <div className="flex items-center gap-4 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#e6f2f6] text-[#005F85]">
              <Bookmark className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-2xl font-bold leading-tight text-[#1e293b]">24</p>
              <p className="mt-0.5 text-xs font-medium text-[#64748b]">Saved Queries</p>
            </div>
          </div>

          <div className="flex items-center gap-4 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#e6f2f6] text-[#005F85]">
              <Database className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-2xl font-bold leading-tight text-[#1e293b]">3</p>
              <p className="mt-0.5 text-xs font-medium text-[#64748b]">Connected Databases</p>
            </div>
          </div>
        </section>

        <section className="overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xs">
          <div className="border-b border-slate-100 px-6 py-4">
            <h3 className="text-base font-semibold text-[#1e293b]">Personal Information</h3>
            <p className="mt-0.5 text-xs text-[#64748b]">Your profile & account details at a glance.</p>
          </div>
          <div className="divide-y divide-slate-100">
            <div className="flex flex-col justify-between gap-1 px-6 py-4 sm:flex-row sm:items-center">
              <span className="text-sm font-medium text-[#64748b]">Full Name</span>
              <span className="text-sm font-semibold text-[#1e293b]">{fullName}</span>
            </div>
            <div className="flex flex-col justify-between gap-1 px-6 py-4 sm:flex-row sm:items-center">
              <span className="text-sm font-medium text-[#64748b]">Email Address</span>
              <span className="text-sm font-semibold text-[#1e293b]">{email}</span>
            </div>
            <div className="flex flex-col justify-between gap-1 px-6 py-4 sm:flex-row sm:items-center">
              <span className="text-sm font-medium text-[#64748b]">Member Since</span>
              <span className="text-sm font-semibold text-[#1e293b]">January 2025</span>
            </div>
          </div>
        </section>

        <section className="flex flex-col justify-between gap-4 rounded-2xl border border-[#e2e8f0] bg-white p-6 shadow-xs sm:flex-row sm:items-center">
          <div>
            <h3 className="text-base font-semibold text-[#1e293b]">Account Actions</h3>
            <p className="mt-0.5 text-sm text-[#64748b]">
              Signed in to your Clariva workspace on this device.
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            onClick={() => setSignOutOpen(true)}
            className="h-10 shrink-0 rounded-xl border-rose-200 bg-rose-50 px-5 font-semibold text-rose-600 hover:border-rose-300 hover:bg-rose-100 hover:text-rose-700"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            Sign Out
          </Button>
        </section>
      </div>

      {signOutOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="sign-out-title"
        >
          <div className="w-full max-w-sm space-y-5 rounded-2xl border border-[#e2e8f0] bg-white p-6 shadow-xl">
            <div className="flex items-start gap-3.5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-rose-100 bg-rose-50 text-rose-600">
                <LogOut className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h3 id="sign-out-title" className="text-base font-bold text-[#1e293b]">
                  Ready to sign out?
                </h3>
                <p className="mt-1 text-sm text-[#64748b]">
                  You can jump right back in anytime to ask questions and check your saved history.
                </p>
              </div>
            </div>
            <div className="flex items-center justify-end gap-2.5">
              <Button type="button" variant="outline" onClick={() => setSignOutOpen(false)}>
                Cancel
              </Button>
              <Button
                type="button"
                onClick={() => void handleSignOut()}
                className="bg-rose-600 text-white hover:bg-rose-700"
              >
                Sign Out
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
