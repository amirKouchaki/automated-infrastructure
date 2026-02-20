# 05 - DNS Design

## Domain Model

- Base domain: `mumla.ir`
- Bind9 serves private records for VPN/home-network clients.
- External internet availability is not a current requirement.

## Split-Horizon Strategy

- Strategy uses absence of public records for private apps.
- No divergent public/private answer sets are required at this baseline.

## Baseline Status

- Bind9 role is scaffolded only.
- Initial private record set requires explicit user input before implementation.
