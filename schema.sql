-- Run this once in your Supabase Dashboard → SQL Editor

CREATE TABLE IF NOT EXISTS scheduled_posts (
  id             UUID        DEFAULT gen_random_uuid() PRIMARY KEY,
  created_at     TIMESTAMPTZ DEFAULT now(),
  scheduled_date DATE        NOT NULL,
  scheduled_time TIME        NOT NULL,
  platform       TEXT        NOT NULL CHECK (platform IN ('instagram', 'youtube')),
  title          TEXT        NOT NULL,
  description    TEXT,
  drive_file_id  TEXT,
  thumbnail_url  TEXT,
  status         TEXT        DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'published', 'draft'))
);

-- Allow the anonymous key used in the browser full access.
-- Lock this down with proper auth rules when you add user accounts.
ALTER TABLE scheduled_posts ENABLE ROW LEVEL SECURITY;

CREATE POLICY "anon_full_access" ON scheduled_posts
  FOR ALL USING (true) WITH CHECK (true);
