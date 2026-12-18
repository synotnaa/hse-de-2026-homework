create table if not exists mart_day (
    city text not null,
    day text not null,
    low real not null,
    high real not null check (high >= low),
    spread real not null,
    cold integer not null check (cold in (0, 1)),
    primary key (city, day)
);

create index if not exists by_cold on mart_day(city, cold, day, low, high, spread);

create table if not exists mart_group (
    city text not null,
    cold integer not null,
    days integer not null,
    lowest real not null,
    highest real not null,
    spread_sum real not null,
    primary key (city, cold)
);
