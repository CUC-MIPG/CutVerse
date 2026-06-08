/**
 * Parser/serializer for ~/.useit/computers in an SSH-config-like format.
 */

import type { ComputerConfig, ComputerType } from '../../src/types/computer';
import { DEFAULT_PORTS } from '../../src/types/computer';

const FIELD_MAP: Record<string, keyof ComputerConfig> = {
  type: 'type',
  vmname: 'vmName',
  host: 'host',
  localengineport: 'localEnginePort',
  computerserverport: 'computerServerPort',
  username: 'username',
  password: 'password',
  vncport: 'vncPort',
  wsport: 'wsPort',
  ospassword: 'osPassword',
  tags: 'tags',
  capabilities: 'capabilities',
  description: 'description',
};

const NUMBER_FIELDS = new Set<keyof ComputerConfig>([
  'localEnginePort',
  'computerServerPort',
  'vncPort',
  'wsPort',
]);

const ARRAY_FIELDS = new Set<keyof ComputerConfig>(['tags', 'capabilities']);

export function parseComputersConfig(content: string): ComputerConfig[] {
  const lines = content.split(/\r?\n/);
  const computers: ComputerConfig[] = [];
  let current: Partial<ComputerConfig> | null = null;

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();

    if (!trimmed || trimmed.startsWith('#')) {
      continue;
    }

    const computerMatch = trimmed.match(/^Computer\s+(.+)$/i);
    if (computerMatch) {
      if (current?.name) {
        computers.push(finalizeComputer(current));
      }
      current = {
        name: computerMatch[1].trim(),
        tags: [],
        capabilities: [],
      };
      continue;
    }

    if (!current) {
      continue;
    }

    const isIndented = rawLine.startsWith(' ') || rawLine.startsWith('\t');
    if (!isIndented) {
      continue;
    }

    const propMatch = trimmed.match(/^(\w+)\s+(.+)$/);
    if (!propMatch) {
      continue;
    }

    const key = propMatch[1].toLowerCase();
    const rawValue = propMatch[2].trim();
    const field = FIELD_MAP[key];

    if (!field) {
      continue;
    }

    let parsedValue: unknown = rawValue;

    if (NUMBER_FIELDS.has(field)) {
      const n = Number.parseInt(rawValue, 10);
      if (Number.isNaN(n)) {
        console.warn(`[ComputerConfigParser] Invalid number for ${key}: ${rawValue}`);
        continue;
      }
      parsedValue = n;
    } else if (ARRAY_FIELDS.has(field)) {
      parsedValue = rawValue
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean);
    } else if (field === 'type') {
      parsedValue = rawValue.toLowerCase() as ComputerType;
    }

    (current as Record<string, unknown>)[field] = parsedValue;
  }

  if (current?.name) {
    computers.push(finalizeComputer(current));
  }

  return computers;
}

function finalizeComputer(partial: Partial<ComputerConfig>): ComputerConfig {
  return {
    name: partial.name || 'Unknown',
    type: partial.type || 'physical',
    vmName: partial.vmName,
    host: partial.host || 'localhost',
    localEnginePort: partial.localEnginePort ?? DEFAULT_PORTS.localEngine,
    computerServerPort: partial.computerServerPort ?? DEFAULT_PORTS.computerServer,
    username: partial.username,
    password: partial.password,
    vncPort: partial.vncPort ?? DEFAULT_PORTS.vnc,
    wsPort: partial.wsPort ?? DEFAULT_PORTS.ws,
    osPassword: partial.osPassword,
    tags: partial.tags || [],
    capabilities: partial.capabilities || [],
    description: partial.description,
  };
}

export function serializeComputersConfig(configs: ComputerConfig[]): string {
  const lines: string[] = [
    '# UseIt Computers Configuration',
    '# SSH-config-like format: each Computer block defines one machine.',
    '#',
    '# Example:',
    '# Computer VM-Dev',
    '#     Type vm',
    '#     VMName UseIt-Dev-VM-14',
    '#     Host auto',
    '#     LocalEnginePort 8324',
    '#',
    '',
  ];

  for (const config of configs) {
    // "This PC" is generated automatically and should not be persisted.
    if (config.type === 'thispc') {
      continue;
    }

    lines.push(`Computer ${config.name}`);
    lines.push(`    Type ${config.type}`);

    if (config.vmName) {
      lines.push(`    VMName ${config.vmName}`);
    }

    lines.push(`    Host ${config.host}`);

    if (config.localEnginePort !== DEFAULT_PORTS.localEngine) {
      lines.push(`    LocalEnginePort ${config.localEnginePort}`);
    }
    if (config.computerServerPort !== DEFAULT_PORTS.computerServer) {
      lines.push(`    ComputerServerPort ${config.computerServerPort}`);
    }
    if (config.vncPort !== DEFAULT_PORTS.vnc) {
      lines.push(`    VNCPort ${config.vncPort}`);
    }
    if (config.wsPort !== DEFAULT_PORTS.ws) {
      lines.push(`    WSPort ${config.wsPort}`);
    }

    if (config.username) {
      lines.push(`    Username ${config.username}`);
    }
    if (config.password) {
      lines.push(`    Password ${config.password}`);
    }
    if (config.osPassword) {
      lines.push(`    OSPassword ${config.osPassword}`);
    }

    if (config.tags.length > 0) {
      lines.push(`    Tags ${config.tags.join(', ')}`);
    }
    if (config.capabilities.length > 0) {
      lines.push(`    Capabilities ${config.capabilities.join(', ')}`);
    }

    if (config.description) {
      lines.push(`    Description ${config.description}`);
    }

    lines.push('');
  }

  return lines.join('\n');
}

export function generateExampleConfig(): string {
  return `# UseIt Computers Configuration
# SSH-config-like format: each Computer block defines one machine.
#
# Fields:
#   Computer    - unique display name
#   Type        - vm | physical | cloud
#   VMName      - Hyper-V VM name (for Type=vm)
#   Host        - machine IP/FQDN or "auto" (auto-resolve VM IP)
#   LocalEnginePort    - Local Engine port (default: 8324)
#   ComputerServerPort - Computer Server port (default: 8080)
#   Username    - VM login username
#   Password    - VM login password
#   VNCPort     - VNC port (default: 5900)
#   WSPort      - websocket proxy port (default: 16080)
#   OSPassword  - OS unlock/login password
#   Tags        - comma-separated tags
#   Capabilities - comma-separated capabilities, e.g. excel, autocad, browser
#   Description - free-text description
#
# Note: "This PC" is auto-added and does not need configuration.

# VM example
Computer VM-Dev
    Type vm
    VMName UseIt-Dev-VM-14
    Host auto
    Username useit
    Password 12345678
    OSPassword 123456
    Description Development VM

# Physical machine example
# Computer Office-PC
#     Type physical
#     Host 192.168.1.100
#     Description Office workstation

# Cloud machine example
# Computer Cloud-Server
#     Type cloud
#     Host myserver.example.com
#     Description Cloud test server
`;
}
