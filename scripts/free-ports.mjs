import { execSync } from 'node:child_process'

const PORTS = [3000, 8000]

function getPidsOnPort(port) {
  const pids = new Set()
  try {
    if (process.platform === 'win32') {
      const out = execSync('netstat -ano -p tcp', { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] })
      for (const line of out.split(/\r?\n/)) {
        if (!line.includes('LISTENING')) continue
        const parts = line.trim().split(/\s+/)
        if (parts.length < 5) continue
        const localAddr = parts[1]
        const pid = Number(parts[4])
        if (localAddr.endsWith(`:${port}`) && pid > 0 && pid !== process.pid) {
          pids.add(pid)
        }
      }
    } else {
      const out = execSync(`lsof -ti tcp:${port} -sTCP:LISTEN`, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] })
      for (const line of out.split(/\r?\n/)) {
        const pid = Number(line.trim())
        if (pid > 0 && pid !== process.pid) pids.add(pid)
      }
    }
  } catch {
    // No listener on port
  }
  return [...pids]
}

for (const port of PORTS) {
  const pids = getPidsOnPort(port)
  for (const pid of pids) {
    try {
      if (process.platform === 'win32') {
        execSync(`taskkill /F /T /PID ${pid}`, { stdio: 'ignore' })
      } else {
        process.kill(pid, 'SIGKILL')
      }
      console.log(`[LeakGuard] Freed existing process (PID ${pid}) on port ${port}`)
    } catch {
      // Process already exited
    }
  }
}
