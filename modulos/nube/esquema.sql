-- Ayünka · esquema "ayunka" para Supabase (Postgres).
--
-- SOLO PARA PROYECTOS NUEVOS. Pégalo en el editor SQL de un proyecto de Supabase recién creado y
-- nunca sobre una base que ya tenga datos en uso: crea un esquema propio, tablas, permisos y un
-- bucket, y no está pensado para convivir con otras tablas ni para migrarlas.
--
-- Se puede correr dos veces seguidas sin error (create ... if not exists, drop policy if exists
-- antes de cada create policy). No borra nada: quitar el esquema es manual (ver desinstalar.sh).
--
-- Modelo de acceso (el que usa el código): las apps del navegador entran con la llave pública
-- (anon) y luego con correo y clave (signInWithPassword), o sea con el rol "authenticated". Cada
-- fila lleva una columna "dueno" que se llena sola con la cuenta que la crea (auth.uid()), y cada
-- cuenta solo ve y cambia las suyas. Un proyecto de Supabase por taller; varios equipos comparten
-- la misma cuenta. El puente de la impresora y el flujo del historial escriben con la llave de
-- servicio, que se salta las políticas. Aun así, cierra el registro abierto en Authentication.

create schema if not exists ayunka;

-- Cabecera del espacio de trabajo: parámetros de costeo y la marca de la última edición.
create table if not exists ayunka.espacios (
  espacio     text primary key,
  params      jsonb  not null default '{}'::jsonb,
  actualizado bigint not null default 0,      -- milisegundos desde 1970 (Date.now() del navegador)
  por_quien   text,
  motivo      text,
  dueno       uuid not null default auth.uid()
);

-- Una tabla por colección de Studio; cada fila es una ficha en la columna jsonb "ficha".
create table if not exists ayunka.productos (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.filamentos (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.clientes (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.pedidos (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.ventas (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.gastos (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.bandejas (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.cotizaciones (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.disenos3d (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));
create table if not exists ayunka.movimientos (
  espacio text not null, id text not null, actualizado bigint not null default 0,
  ficha jsonb not null default '{}'::jsonb, dueno uuid not null default auth.uid(),
  primary key (espacio, id));

-- Estado vivo de la impresora: una fila por espacio, la escribe el puente-impresora con la cuenta del taller.
create table if not exists ayunka.impresora_estado (
  espacio     text primary key,
  estado      text,
  capa_actual numeric,
  capa_total  numeric,
  progreso    numeric,                         -- 0 a 100
  actualizado timestamptz not null default now(),
  dueno       uuid default auth.uid()          -- la cuenta que escribe; null solo si escribe la llave de servicio (modo heredado)
);

-- Seguridad a nivel de fila en todas las tablas.
alter table ayunka.espacios          enable row level security;
alter table ayunka.productos         enable row level security;
alter table ayunka.filamentos        enable row level security;
alter table ayunka.clientes          enable row level security;
alter table ayunka.pedidos           enable row level security;
alter table ayunka.ventas            enable row level security;
alter table ayunka.gastos            enable row level security;
alter table ayunka.bandejas          enable row level security;
alter table ayunka.cotizaciones      enable row level security;
alter table ayunka.disenos3d         enable row level security;
alter table ayunka.movimientos       enable row level security;
alter table ayunka.impresora_estado  enable row level security;

-- Políticas: cada cuenta lee y escribe solo las filas cuyo dueno es ella. El estado de la impresora
-- lo escribe el puente con la cuenta del taller (alta y cambio, sin borrar). Solo la llave de servicio
-- (modo heredado del puente) escribe sin dueno, y esa fila la ve cualquier cuenta con sesión.
drop policy if exists espacios_cuenta on ayunka.espacios;
create policy espacios_cuenta on ayunka.espacios
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists productos_cuenta on ayunka.productos;
create policy productos_cuenta on ayunka.productos
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists filamentos_cuenta on ayunka.filamentos;
create policy filamentos_cuenta on ayunka.filamentos
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists clientes_cuenta on ayunka.clientes;
create policy clientes_cuenta on ayunka.clientes
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists pedidos_cuenta on ayunka.pedidos;
create policy pedidos_cuenta on ayunka.pedidos
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists ventas_cuenta on ayunka.ventas;
create policy ventas_cuenta on ayunka.ventas
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists gastos_cuenta on ayunka.gastos;
create policy gastos_cuenta on ayunka.gastos
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists bandejas_cuenta on ayunka.bandejas;
create policy bandejas_cuenta on ayunka.bandejas
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists cotizaciones_cuenta on ayunka.cotizaciones;
create policy cotizaciones_cuenta on ayunka.cotizaciones
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists disenos3d_cuenta on ayunka.disenos3d;
create policy disenos3d_cuenta on ayunka.disenos3d
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists movimientos_cuenta on ayunka.movimientos;
create policy movimientos_cuenta on ayunka.movimientos
  for all to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());
drop policy if exists impresora_estado_lectura on ayunka.impresora_estado;
create policy impresora_estado_lectura on ayunka.impresora_estado
  for select to authenticated using (dueno is null or dueno = auth.uid());
drop policy if exists impresora_estado_alta on ayunka.impresora_estado;
create policy impresora_estado_alta on ayunka.impresora_estado
  for insert to authenticated with check (dueno = auth.uid());
drop policy if exists impresora_estado_cambio on ayunka.impresora_estado;
create policy impresora_estado_cambio on ayunka.impresora_estado
  for update to authenticated using (dueno = auth.uid()) with check (dueno = auth.uid());

-- Permisos de tabla (además de las políticas). anon no recibe nada: sin sesión no se ve nada.
grant usage on schema ayunka to authenticated, service_role;
grant select, insert, update, delete on
  ayunka.espacios, ayunka.productos, ayunka.filamentos, ayunka.clientes, ayunka.pedidos,
  ayunka.ventas, ayunka.gastos, ayunka.bandejas, ayunka.cotizaciones, ayunka.disenos3d,
  ayunka.movimientos
  to authenticated, service_role;
grant select, insert, update on ayunka.impresora_estado to authenticated;
grant select, insert, update, delete on ayunka.impresora_estado to service_role;

-- Cambios en vivo (Studio se suscribe a estas tablas). Solo si el proyecto tiene la publicación.
do $$
declare t text;
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    foreach t in array array['espacios','productos','filamentos','clientes','pedidos','ventas',
                             'gastos','bandejas','cotizaciones','disenos3d','movimientos']
    loop
      if not exists (select 1 from pg_publication_tables
                     where pubname = 'supabase_realtime' and schemaname = 'ayunka' and tablename = t) then
        execute format('alter publication supabase_realtime add table ayunka.%I', t);
      end if;
    end loop;
  end if;
end $$;

-- Almacén de archivos: bucket privado "archivos" (el nombre que Studio llama `bucket` en su
-- configuración). Ahí deja el flujo del historial su historial.json y su bandeja.json.
insert into storage.buckets (id, name, public)
  values ('archivos', 'archivos', false)
  on conflict (id) do nothing;

drop policy if exists archivos_lectura on storage.objects;
create policy archivos_lectura on storage.objects
  for select to authenticated using (bucket_id = 'archivos' and auth.uid() is not null);
