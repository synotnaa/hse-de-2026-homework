-- Если день перешёл в другую группу, нужно обновить обе
create temp table changed as
select * from incoming
except
select * from mart_day;

create temp table affected as
select city, cold from changed
union
select d.city, d.cold
from mart_day d join changed c using (city, day);

insert or replace into mart_day select * from changed;

delete from mart_group where (city, cold) in (select * from affected);

insert into mart_group
select d.city, d.cold, count(*), min(low), max(high), round(sum(spread), 1)
from affected a join mart_day d using (city, cold)
group by d.city, d.cold;

drop table affected;
drop table changed;
drop table incoming;
