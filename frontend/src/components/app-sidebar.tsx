"use client"

import * as React from "react"
import Link from "next/link"
import { NavMain } from "@/components/nav-main"
import { NavUser } from "@/components/nav-user"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"
import {
  LayoutDashboardIcon,
  CreditCardIcon,
  ChartAreaIcon,
  LandmarkIcon,
  BellIcon,
} from "lucide-react"

const data = {
  navBenefits: [
    { title: "Overview", url: "/benefits", icon: <LayoutDashboardIcon /> },
    { title: "My Cards", url: "/benefits/cards", icon: <CreditCardIcon /> },
    { title: "Offers & Rules", url: "/benefits/offers", icon: <BellIcon /> },
    { title: "Which Card?", url: "/benefits/ask", icon: <ChartAreaIcon /> },
  ],
  user: {
    name: "Personal workspace",
    email: "Local benefits manager",
    avatar: "/avatars/user.jpg",
  },

}

export function AppSidebar({ ...props }: React.ComponentProps<typeof Sidebar>) {
  return (
    <Sidebar variant="inset" {...props}>
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" render={<Link href="/benefits" />}>
              <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
                <LandmarkIcon className="size-4" />
              </div>
              <div className="grid flex-1 text-left text-sm leading-tight">
                <span className="truncate font-semibold">Benefits</span>
                <span className="truncate text-xs text-muted-foreground">
                  Cards & rewards
                </span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        <NavMain items={data.navBenefits} label="Benefits" />
      </SidebarContent>
      <SidebarFooter>
        <NavUser user={data.user} />
      </SidebarFooter>
    </Sidebar>
  )
}
