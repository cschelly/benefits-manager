"use client"

import Link from "next/link"
import { ArrowLeftIcon, BellIcon, ChartAreaIcon, CodeIcon, CreditCardIcon, LandmarkIcon, LayoutDashboardIcon } from "lucide-react"
import { NavMain } from "@/components/nav-main"
import { Sidebar, SidebarContent, SidebarFooter, SidebarHeader, SidebarMenu, SidebarMenuButton, SidebarMenuItem, useSidebar } from "@/components/ui/sidebar"
import { codeUrl, projectUrl } from "./site"

const pages = [
  { title: "Overview", url: "/benefits", icon: <LayoutDashboardIcon /> },
  { title: "My Cards", url: "/benefits/cards", icon: <CreditCardIcon /> },
  { title: "Offers & Rules", url: "/benefits/offers", icon: <BellIcon /> },
  { title: "Which Card?", url: "/benefits/ask", icon: <ChartAreaIcon /> },
]

export function DemoSidebar() {
  const { setOpenMobile } = useSidebar()
  return (
    <Sidebar variant="inset">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" render={<Link href="/benefits" />}>
              <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground"><LandmarkIcon className="size-4" /></div>
              <div className="grid flex-1 text-left text-sm leading-tight"><span className="truncate font-semibold">Benefits</span><span className="truncate text-xs text-muted-foreground">Demo with made-up cards</span></div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent onClick={() => setOpenMobile(false)}><NavMain items={pages} label="Benefits" /></SidebarContent>
      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem><SidebarMenuButton render={<a href={projectUrl} />}><ArrowLeftIcon />About this project</SidebarMenuButton></SidebarMenuItem>
          <SidebarMenuItem><SidebarMenuButton render={<a href={codeUrl} />}><CodeIcon />See the code</SidebarMenuButton></SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  )
}
