-- ============================================================
-- HR Leave Orchestrator — v1 Schema
-- Run this in Supabase SQL Editor (Database -> SQL Editor -> New query)
-- ============================================================

-- Teams (kept minimal in v1 — needed for manager lookup, not coverage checks yet)
create table teams (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    manager_id uuid,  -- FK added after employees table exists
    created_at timestamptz default now()
);

-- Employees
create table employees (
    id uuid primary key default gen_random_uuid(),
    full_name text not null,
    email text unique not null,
    slack_user_id text,  -- for Slack HITL notifications later
    manager_id uuid references employees(id),
    team_id uuid references teams(id),
    employment_type text not null check (employment_type in ('full_time', 'part_time', 'contractor', 'probation')),
    start_date date not null,  -- used for tenure calculations
    is_manager boolean default false,
    created_at timestamptz default now()
);

-- Now that employees exists, link team -> manager
alter table teams add constraint fk_team_manager
    foreign key (manager_id) references employees(id);

-- Leave policies (per leave_type + employment_type combination)
create table leave_policies (
    id uuid primary key default gen_random_uuid(),
    leave_type text not null,  -- 'annual', 'sick', 'unpaid', 'bereavement', etc.
    employment_type text not null,
    min_notice_days integer not null default 0,
    max_consecutive_days integer,  -- null = no cap
    requires_manager_approval boolean not null default true,
    annual_allocation_days numeric not null default 0,  -- how many days/year granted
    created_at timestamptz default now(),
    unique (leave_type, employment_type)
);

-- Leave balances (per employee, per leave_type, per year)
create table leave_balances (
    id uuid primary key default gen_random_uuid(),
    employee_id uuid not null references employees(id),
    leave_type text not null,
    year integer not null,
    allocated numeric not null default 0,
    used numeric not null default 0,
    remaining numeric generated always as (allocated - used) stored,
    updated_at timestamptz default now(),
    unique (employee_id, leave_type, year)
);

-- Leave requests — the core transactional table + audit trail
create table leave_requests (
    id uuid primary key default gen_random_uuid(),
    employee_id uuid not null references employees(id),
    leave_type text not null,
    start_date date not null,
    end_date date not null,
    duration_days numeric not null,
    reason text,
    status text not null default 'pending' check (status in ('pending', 'approved', 'rejected', 'cancelled')),
    decision_path text check (decision_path in ('auto_approved', 'auto_rejected', 'manager_approved', 'manager_rejected')),
    approver_id uuid references employees(id),  -- null if auto-decided
    reasoning text,  -- the eligibility agent's explanation — audit trail
    thread_id text,  -- LangGraph checkpointer thread id for this conversation
    created_at timestamptz default now(),
    decided_at timestamptz
);

-- Conversation messages (raw log of the multi-turn chat, useful for debugging + LangSmith cross-reference)
create table conversation_messages (
    id uuid primary key default gen_random_uuid(),
    thread_id text not null,
    employee_id uuid references employees(id),
    role text not null check (role in ('employee', 'agent', 'manager')),
    content text not null,
    created_at timestamptz default now()
);

-- Indexes for common lookups
create index idx_leave_requests_employee on leave_requests(employee_id);
create index idx_leave_requests_status on leave_requests(status);
create index idx_leave_balances_employee on leave_balances(employee_id, year);
create index idx_conversation_thread on conversation_messages(thread_id);

-- ============================================================
-- Seed data — a few employees, policies, balances for testing
-- ============================================================

-- Policies
insert into leave_policies (leave_type, employment_type, min_notice_days, max_consecutive_days, requires_manager_approval, annual_allocation_days) values
('annual', 'full_time', 3, 15, true, 25),
('sick', 'full_time', 0, 5, false, 10),
('unpaid', 'full_time', 7, null, true, 0),
('annual', 'probation', 3, 5, true, 10),
('sick', 'probation', 0, 3, true, 5),
('unpaid', 'probation', 14, null, true, 0);

-- Teams
insert into teams (id, name) values
('11111111-1111-1111-1111-111111111111', 'Engineering');

-- Employees (manager first, no manager_id, then reports)
insert into employees (id, full_name, email, manager_id, team_id, employment_type, start_date, is_manager) values
('22222222-2222-2222-2222-222222222222', 'Sara Manager', 'sara.manager@example.com', null, '11111111-1111-1111-1111-111111111111', 'full_time', '2021-01-10', true);

update teams set manager_id = '22222222-2222-2222-2222-222222222222' where id = '11111111-1111-1111-1111-111111111111';

insert into employees (id, full_name, email, manager_id, team_id, employment_type, start_date, is_manager) values
('33333333-3333-3333-3333-333333333333', 'Employee One', 'employee.one@example.com', '22222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'full_time', '2023-03-01', false),
('44444444-4444-4444-4444-444444444444', 'Employee Two (Probation)', 'employee.two@example.com', '22222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'probation', '2026-06-01', false);

-- Balances for 2026
insert into leave_balances (employee_id, leave_type, year, allocated, used) values
('33333333-3333-3333-3333-333333333333', 'annual', 2026, 25, 5),
('33333333-3333-3333-3333-333333333333', 'sick', 2026, 10, 1),
('44444444-4444-4444-4444-444444444444', 'annual', 2026, 10, 0),
('44444444-4444-4444-4444-444444444444', 'sick', 2026, 5, 0);
