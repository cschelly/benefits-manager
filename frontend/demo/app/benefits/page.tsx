import type { Metadata } from "next"
import { BenefitsWorkspace } from "@/components/benefits/workspace"
import { siteUrl } from "../../site"

export const metadata: Metadata = { alternates: siteUrl ? { canonical: "/" } : undefined }
export default function Page() { return <BenefitsWorkspace /> }
