import { LogOut } from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import type { Me } from "@/lib/api";

const RANK = { owner: "Owner", admin: "Admin", staff: "Staff" };
const initials = (name: string) => name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("");

/** Who is signed in. Initials, not a photo: we hold no photos of people. */
export function Profile({ me, onLeave }: { me: Me; onLeave: () => void }) {
  const face = <Avatar className="size-10"><AvatarFallback className="bg-primary font-semibold text-white">{initials(me.name)}</AvatarFallback></Avatar>;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={`Your profile: ${me.name}, ${RANK[me.rank]}`} className="flex min-h-11 items-center gap-3 rounded-lg text-left text-foreground hover:bg-muted md:w-full md:p-2">
        {face}
        <span className="hidden min-w-0 md:block"><span className="block truncate font-semibold">{me.name}</span><span className="block text-sidebar-foreground">{RANK[me.rank]}</span></span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-56">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="flex items-center gap-3 py-2 text-foreground">
            {face}<span><span className="block text-base font-semibold">{me.name}</span><span className="block font-normal text-muted-foreground">{RANK[me.rank]} at {me.place}</span></span>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem className="min-h-11" onClick={onLeave}><LogOut aria-hidden />{me.simulation ? "Back to the chats" : "Sign out"}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
