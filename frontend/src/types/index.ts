export type RoleType = 'admin' | 'manager' | 'worker';

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: RoleType;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface AuthStatus {
  initialized: boolean;
  farm_name: string | null;
}

export interface FarmSettings {
  id: number;
  farm_name: string;
  location: string;
  currency: string;
  timezone: string;
  chick_max_days: number;
  grower_max_days: number;
  vaccine_alert_days: number;
  mortality_alert_pct: number;
  mortality_alert_count: number;
  egg_decline_alert_pct: number;
  poor_growth_decline_pct: number;
  phone: string;
  notes: string;
  updated_at: string;
}

export interface Shed {
  id: number;
  name: string;
  code: string;
  shed_type: string;
  capacity: number;
  notes: string;
  is_active: boolean;
  current_occupancy: number;
  available_capacity: number;
  utilization_pct: number;
  created_at: string;
}

export interface Breed {
  id: number;
  name: string;
  purpose: string;
  description: string;
  created_at: string;
}

export interface Flock {
  id: number;
  code: string;
  name: string;
  breed_id: number | null;
  breed_name: string | null;
  primary_shed_id: number | null;
  primary_shed_name: string | null;
  hatch_date: string | null;
  age_class_override: string | null;
  current_age_class: 'chick' | 'grower' | 'adult';
  sex: string;
  purpose: string;
  source: string;
  status: string;
  live_birds: number;
  eligible_hens: number;
  laying_hens: number;
  laying_status: string;
  shed_breakdown: { shed_id: number; shed_name: string; shed_code: string; live_birds: number }[];
  notes: string;
  created_at: string;
}

export interface Bird {
  id: number;
  tag_id: string;
  name: string;
  flock_id: number | null;
  flock_name: string | null;
  breed_id: number | null;
  breed_name: string | null;
  shed_id: number | null;
  shed_name: string | null;
  hatch_date: string | null;
  current_age_class: string;
  sex: string;
  status: string;
  notes: string;
  created_at: string;
}

export interface PopulationLedgerEntry {
  id: number;
  event_id: string;
  event_date: string;
  event_type: string;
  flock_id: number;
  flock_name: string | null;
  bird_id: number | null;
  bird_tag: string | null;
  shed_id: number;
  shed_name: string | null;
  quantity: number;
  quantity_delta: number;
  reference_type: string | null;
  reference_id: string | null;
  transfer_pair_id: string | null;
  notes: string;
  created_at: string;
}

export interface LayingStatusRecord {
  id: number;
  event_id: string;
  flock_id: number;
  flock_name: string | null;
  bird_id: number | null;
  effective_date: string;
  eligible_hens: number;
  laying_hens: number;
  status: string;
  notes: string;
  created_at: string;
}

export interface EggCollection {
  id: number;
  event_id: string;
  collection_date: string;
  flock_id: number;
  flock_name: string | null;
  shed_id: number;
  shed_name: string | null;
  morning_qty: number;
  afternoon_qty: number;
  evening_qty: number;
  total_qty: number;
  good_qty: number;
  small_qty: number;
  cracked_qty: number;
  dirty_qty: number;
  rejected_qty: number;
  usable_qty: number;
  laying_hens_on_date: number;
  hen_day_pct: number | null;
  notes: string;
  created_at: string;
}

export interface EggInventorySummary {
  available_eggs: number;
  total_collected_usable: number;
  total_collected_rejected: number;
  total_opening: number;
  total_positive_adjustments: number;
  total_sold: number;
  total_hatchery_set: number;
  total_other_removals: number;
}

export interface EggInventoryLedgerEntry {
  id: number;
  event_id: string;
  event_date: string;
  event_type: string;
  quantity: number;
  quantity_delta: number;
  flock_id: number | null;
  flock_name: string | null;
  notes: string;
  created_at: string;
}

export interface WeightRecord {
  id: number;
  event_id: string;
  recorded_date: string;
  record_type: 'individual' | 'flock_sample';
  flock_id: number | null;
  flock_name: string | null;
  bird_id: number | null;
  bird_tag: string | null;
  shed_id: number | null;
  weight_value: number;
  unit: 'g' | 'kg';
  weight_grams: number;
  sample_size: number;
  notes: string;
  created_at: string;
}

export interface FeedProduct {
  id: number;
  name: string;
  category: string;
  unit: string;
  reorder_threshold: number;
  unit_cost_default: number;
  supplier: string;
  notes: string;
  is_active: boolean;
  on_hand: number;
  is_low_stock: boolean;
  created_at: string;
}

export interface FeedLedgerEntry {
  id: number;
  event_id: string;
  event_date: string;
  feed_product_id: number;
  feed_product_name: string | null;
  unit: string | null;
  event_type: string;
  quantity: number;
  quantity_delta: number;
  unit_cost: number;
  total_cost: number;
  flock_id: number | null;
  flock_name: string | null;
  supplier: string;
  notes: string;
  created_at: string;
}

export interface HealthEvent {
  id: number;
  event_id: string;
  event_date: string;
  event_type: string;
  flock_id: number;
  flock_name: string | null;
  symptoms: string;
  affected_count: number;
  treatment: string;
  medication: string;
  follow_up_date: string | null;
  status: string;
  cost: number;
  notes: string;
  created_at: string;
}

export interface Vaccination {
  id: number;
  event_id: string;
  flock_id: number;
  flock_name: string | null;
  vaccine_name: string;
  scheduled_date: string;
  administered_date: string | null;
  dose: string;
  route: string;
  status: string;
  administered_by: string;
  follow_up_date: string | null;
  notes: string;
  created_at: string;
}

export interface MortalityRecord {
  id: number;
  event_id: string;
  event_date: string;
  flock_id: number;
  flock_name: string | null;
  bird_tag: string | null;
  shed_id: number;
  shed_name: string | null;
  quantity: number;
  cause: string;
  cause_details: string;
  created_at: string;
}

export interface HatcheryBatch {
  id: number;
  event_id: string;
  batch_code: string;
  set_date: string;
  expected_hatch_date: string;
  actual_hatch_date: string | null;
  source_flock_name: string | null;
  eggs_set: number;
  deduct_from_egg_stock: boolean;
  fertile_eggs: number;
  hatched_chicks: number;
  unhatched_eggs: number;
  culled_chicks: number;
  hatch_rate_pct: number | null;
  status: string;
  destination_shed_id: number | null;
  destination_flock_id: number | null;
  notes: string;
  created_at: string;
}

export interface AlertItem {
  alert_key: string;
  alert_type: 'low_feed' | 'vaccine_due' | 'unusual_mortality' | 'poor_growth' | 'egg_decline';
  severity: 'info' | 'warning' | 'critical';
  title: string;
  message: string;
  entity_type: string;
  entity_id: number | null;
  metric_value: number | null;
  threshold_value: number | null;
  acknowledged: boolean;
  acknowledged_at: string | null;
}

export interface Customer {
  id: number;
  name: string;
  phone: string;
  email: string;
  address: string;
  notes: string;
}

export interface Sale {
  id: number;
  event_id: string;
  sale_number: string;
  sale_date: string;
  customer_id: number | null;
  customer_name_snapshot: string;
  sale_type: 'eggs' | 'birds' | 'other';
  flock_id: number | null;
  flock_name: string | null;
  shed_id: number | null;
  shed_name: string | null;
  quantity: number;
  unit_price: number;
  total_amount: number;
  discount: number;
  net_amount: number;
  amount_paid: number;
  balance_due: number;
  payment_status: 'unpaid' | 'partial' | 'paid';
  notes: string;
  created_at: string;
}

export interface Payment {
  id: number;
  sale_id: number;
  sale_number: string | null;
  payment_date: string;
  amount: number;
  method: string;
  reference: string;
  notes: string;
}

export interface Expense {
  id: number;
  event_id: string;
  expense_date: string;
  category: string;
  description: string;
  amount: number;
  payment_method: string;
  vendor: string;
  source_type: string | null;
  source_id: string | null;
  notes: string;
}

export interface FinanceSummary {
  start_date: string | null;
  end_date: string | null;
  currency: string;
  recognized_revenue: number;
  recorded_expenses: number;
  operating_profit: number;
  cash_collected: number;
  accounts_receivable: number;
  expense_by_category: { category: string; amount: number }[];
  revenue_by_type: { sale_type: string; amount: number }[];
}

export interface DashboardKPIs {
  as_of_date: string;
  currency: string;
  live_birds: number;
  chicks: number;
  growers: number;
  adults: number;
  laying_hens: number;
  eligible_hens: number;
  eggs_today: number;
  eggs_usable_today: number;
  eggs_this_month: number;
  egg_stock_available: number;
  hen_day_production_pct_today: number | null;
  avg_recorded_weight_g: number | null;
  avg_individual_weight_g: number | null;
  avg_flock_sample_weight_g: number | null;
  weight_basis_note: string;
  feed_stock_total: number;
  low_feed_products: number;
  active_sickness_events: number;
  active_affected_birds: number;
  deaths_today: number;
  deaths_this_month: number;
  revenue_this_month: number;
  expenses_this_month: number;
  profit_this_month: number;
  cash_collected_this_month: number;
  receivables_total: number;
  open_alerts_count: number;
  critical_alerts_count: number;
  egg_trend: { date: string; total: number; usable: number }[];
  finance_trend: { month: string; revenue: number; expenses: number; profit: number; cash: number }[];
  population_by_shed: { shed_id: number; name: string; capacity: number; occupancy: number }[];
  population_by_age_class: { age_class: string; count: number }[];
  feed_balances: { id: number; name: string; unit: string; on_hand: number; reorder_threshold: number; is_low: boolean }[];
}

export interface ReportData {
  report_type: string;
  title: string;
  period?: 'week' | 'month' | 'year' | null;
  start_date: string;
  end_date: string;
  generated_at: string;
  currency: string;
  summary: Record<string, string | number | null>;
  columns: string[];
  rows: Record<string, string | number | null>[];
  reconciliation: Record<string, string | boolean>;
}

export interface AuditLog {
  id: number;
  timestamp: string;
  username: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  details_json: string | null;
  ip_address: string | null;
}

export interface BackupInfo {
  filename: string;
  size_bytes: number;
  created_at: string;
}
