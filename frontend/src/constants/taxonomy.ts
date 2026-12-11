import type { UserProfile } from '../types/job';

export interface OptionItem {
  v: string;
  l: string;
  h?: string;
}

export const CATEGORIES: ReadonlyArray<{ v: UserProfile['category']; l: string; h: string }> = [
  { v: 'General', l: 'General / UR', h: 'Standard limit' },
  { v: 'OBC', l: 'OBC (NCL)', h: '+3 years' },
  { v: 'SC', l: 'SC', h: '+5 years' },
  { v: 'ST', l: 'ST', h: '+5 years' },
  { v: 'PwBD', l: 'PwBD', h: '+10 years' },
  { v: 'Ex-Serviceman', l: 'Ex-serviceman', h: '+5 years' },
];

export const RELAX: Record<string, number> = {
  General: 0,
  OBC: 3,
  SC: 5,
  ST: 5,
  PwBD: 10,
  'Ex-Serviceman': 5,
};

export const DEGREES: ReadonlyArray<OptionItem> = [
  { v: '10th', l: '10th / Matric' },
  { v: '12th', l: '12th / Intermediate' },
  { v: 'ITI', l: 'ITI trade' },
  { v: 'Diploma', l: 'Diploma / Polytechnic' },
  { v: 'BTech', l: 'B.Tech / B.E.' },
  { v: 'AnyGraduate', l: 'Any bachelor\u2019s degree' },
  { v: 'MBA', l: 'MBA / PGDM' },
  { v: 'MTech', l: 'M.Tech / M.E.' },
  { v: 'MCA', l: 'MCA' },
  { v: 'MSc', l: 'M.Sc' },
  { v: 'LLB', l: 'LLB / Law' },
  { v: 'MBBS', l: 'MBBS' },
  { v: 'CA', l: 'CA / Chartered Accountant' },
];

export const DEGREE_LABELS: Record<string, string> = Object.fromEntries(
  DEGREES.map((d) => [d.v, d.l]),
);

export const STREAMS: Record<string, string[]> = {
  BTech: ['IT_CS', 'ECE', 'Electrical', 'Mechanical', 'Chemical', 'Civil'],
  MTech: ['IT_CS', 'ECE', 'Electrical', 'Mechanical', 'Chemical', 'Civil'],
  MCA: ['IT_CS'],
  MSc: ['IT_CS'],
  MBA: ['HR', 'Finance'],
  LLB: ['Legal'],
  MBBS: ['Medical'],
  CA: ['Finance'],
};

export const STREAM_LABELS: Record<string, string> = {
  IT_CS: 'IT / Computer Science',
  ECE: 'Electronics & Communication',
  Electrical: 'Electrical',
  Mechanical: 'Mechanical',
  Chemical: 'Chemical',
  Civil: 'Civil',
  HR: 'HR',
  Finance: 'Finance',
  Legal: 'Legal',
  Medical: 'Medical',
  All: 'All branches',
};

export function streamOptions(degree: string): OptionItem[] {
  return (STREAMS[degree] || []).map((v) => ({ v, l: STREAM_LABELS[v] || v }));
}

export const EXPERIENCE: ReadonlyArray<OptionItem> = [
  { v: '0', l: 'Fresher', h: 'No experience yet' },
  { v: '1', l: 'Up to 2 years', h: 'Entry level' },
  { v: '3', l: '2\u20135 years', h: 'Mid level' },
  { v: '7', l: '5\u201310 years', h: 'Senior' },
  { v: '12', l: '10+ years', h: 'Experienced' },
];

export const SECTORS: ReadonlyArray<OptionItem> = [
  { v: 'Central Gov', l: 'Central government', h: 'UPSC, SSC, ministries' },
  { v: 'State Gov', l: 'State government', h: 'State PSCs, departments' },
  { v: 'PSU', l: 'PSU', h: 'BHEL, NTPC, BEL\u2026' },
  { v: 'Semi-Gov', l: 'Semi-government', h: 'Boards, authorities' },
  { v: 'Autonomous', l: 'Autonomous bodies', h: 'Institutes, research' },
  { v: 'Bank/Regulator', l: 'Bank / regulator', h: 'RBI, SBI, IBPS, NABARD' },
];

export const ALL_SECTORS = SECTORS.map((s) => s.v);

export const STATES: ReadonlyArray<OptionItem> = [
  { v: 'All India', l: 'All India', h: 'Every state and UT' },
  { v: 'Andhra Pradesh', l: 'Andhra Pradesh' },
  { v: 'Arunachal Pradesh', l: 'Arunachal Pradesh' },
  { v: 'Assam', l: 'Assam' },
  { v: 'Bihar', l: 'Bihar' },
  { v: 'Chhattisgarh', l: 'Chhattisgarh' },
  { v: 'Goa', l: 'Goa' },
  { v: 'Gujarat', l: 'Gujarat' },
  { v: 'Haryana', l: 'Haryana' },
  { v: 'Himachal Pradesh', l: 'Himachal Pradesh' },
  { v: 'Jharkhand', l: 'Jharkhand' },
  { v: 'Karnataka', l: 'Karnataka' },
  { v: 'Kerala', l: 'Kerala' },
  { v: 'Madhya Pradesh', l: 'Madhya Pradesh' },
  { v: 'Maharashtra', l: 'Maharashtra' },
  { v: 'Manipur', l: 'Manipur' },
  { v: 'Meghalaya', l: 'Meghalaya' },
  { v: 'Mizoram', l: 'Mizoram' },
  { v: 'Nagaland', l: 'Nagaland' },
  { v: 'Odisha', l: 'Odisha' },
  { v: 'Punjab', l: 'Punjab' },
  { v: 'Rajasthan', l: 'Rajasthan' },
  { v: 'Sikkim', l: 'Sikkim' },
  { v: 'Tamil Nadu', l: 'Tamil Nadu' },
  { v: 'Telangana', l: 'Telangana' },
  { v: 'Tripura', l: 'Tripura' },
  { v: 'Uttar Pradesh', l: 'Uttar Pradesh' },
  { v: 'Uttarakhand', l: 'Uttarakhand' },
  { v: 'West Bengal', l: 'West Bengal' },
  { v: 'Andaman and Nicobar Islands', l: 'Andaman & Nicobar' },
  { v: 'Chandigarh', l: 'Chandigarh' },
  { v: 'Dadra and Nagar Haveli and Daman and Diu', l: 'Dadra & Nagar Haveli and Daman & Diu' },
  { v: 'Delhi', l: 'Delhi' },
  { v: 'Jammu and Kashmir', l: 'Jammu & Kashmir' },
  { v: 'Ladakh', l: 'Ladakh' },
  { v: 'Lakshadweep', l: 'Lakshadweep' },
  { v: 'Puducherry', l: 'Puducherry' },
];

export const WIZARD_STEPS = [
  { title: 'Your name', sub: 'For your profile', heading: 'Your name', cta: 'Continue to category' },
  { title: 'Age & category', sub: 'Sets upper age limits', heading: 'Age & category', cta: 'Continue to qualification' },
  { title: 'Qualification', sub: 'Degree and branch', heading: 'Qualification', cta: 'Continue to experience' },
  { title: 'Experience & alerts', sub: 'Work years and sectors', heading: 'Experience & alerts', cta: 'Continue to states' },
  { title: 'States', sub: 'Where you will apply', heading: 'States', cta: 'See my matches' },
] as const;

export const TRUST_META: Record<string, { label: string; cls: string }> = {
  VERIFIED: { label: 'Verified source', cls: 'signal--ok' },
  PARTIAL: { label: 'Official portal', cls: 'signal--soft' },
};
