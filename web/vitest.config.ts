import { defineConfig } from 'vitest/config'

// vmThreads: the default worker pools fail to start on this Windows setup ("reading 'config'").
export default defineConfig({ test: { environment: 'node', include: ['src/**/*.test.ts'], pool: 'vmThreads' } })
