import type { Metadata } from "next"
import { BenefitsWorkspace } from "@/components/benefits/workspace"

export const metadata: Metadata = { robots: { index: false, follow: true } }
export default function Page() { return <BenefitsWorkspace view="offers" /> }
