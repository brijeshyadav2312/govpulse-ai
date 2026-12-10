import { useState } from "react";
import { orgInitials } from "../utils/format";

interface OrgLogoProps {
  organization: string;
  logoUrl?: string;
}

export function OrgLogo({ organization, logoUrl }: OrgLogoProps) {
  const [failed, setFailed] = useState(false);

  if (logoUrl && !failed) {
    return (
      <span className="mono mono--logo" aria-hidden="true">
        <img
          src={logoUrl}
          alt=""
          loading="lazy"
          onError={() => setFailed(true)}
        />
      </span>
    );
  }

  return (
    <span className="mono" aria-hidden="true">
      {orgInitials(organization)}
    </span>
  );
}
