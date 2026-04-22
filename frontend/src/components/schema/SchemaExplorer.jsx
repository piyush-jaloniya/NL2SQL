import { useState, useMemo } from 'react';
import { ChevronRight, ChevronDown, Table2, Key, Link, Search, Loader, Hash, Type, Calendar, ToggleLeft } from 'lucide-react';
import { useSchema } from '../../hooks/useConnections';
import useQueryStore from '../../store/queryStore';

// Map SQL types to icons
function typeIcon(type) {
  const t = type.toUpperCase().split('(')[0];
  if (/INT|NUM|FLOAT|REAL|DECIMAL|DOUBLE/.test(t)) return <Hash className="w-3 h-3 text-blue-400" />;
  if (/CHAR|TEXT|VARCHAR|CLOB|STRING/.test(t)) return <Type className="w-3 h-3 text-green-400" />;
  if (/DATE|TIME|TIMESTAMP/.test(t)) return <Calendar className="w-3 h-3 text-amber-400" />;
  if (/BOOL/.test(t)) return <ToggleLeft className="w-3 h-3 text-purple-400" />;
  return <Hash className="w-3 h-3 text-slate-300" />;
}

function TypeBadge({ type }) {
  const short = type.split('(')[0].toUpperCase().slice(0, 8);
  return <span className="text-[9px] font-mono px-1.5 py-0 rounded bg-slate-800 text-slate-400 border border-slate-700">{short}</span>;
}

function ColumnRow({ col, searchTerm }) {
  const highlighted = searchTerm && col.name.toLowerCase().includes(searchTerm.toLowerCase());
  return (
    <div className={`flex items-center gap-2 pl-8 pr-3 py-1 rounded-md transition-colors ${highlighted ? 'bg-blue-900/30' : 'hover:bg-slate-800'} group`}>
      {col.primary_key
        ? <Key className="w-3 h-3 text-amber-500 flex-shrink-0" />
        : typeIcon(col.type)}
      <span className={`text-xs flex-1 font-mono truncate ${col.primary_key ? 'text-amber-500 font-semibold' : 'text-slate-300'}`}>
        {col.name}
      </span>
      <TypeBadge type={col.type} />
      {!col.nullable && (
        <span className="text-[9px] text-red-400 opacity-0 group-hover:opacity-100 transition-opacity font-mono">NN</span>
      )}
    </div>
  );
}

function TableNode({ name, info, search, defaultOpen }) {
  const [open, setOpen] = useState(defaultOpen || false);

  const filteredCols = useMemo(() => {
    if (!search) return info.columns;
    return info.columns.filter(c =>
      c.name.toLowerCase().includes(search.toLowerCase())
    );
  }, [info.columns, search]);

  // Force open when searching and has matching columns
  const isOpen = open || (!!search && filteredCols.length > 0);

  if (search && filteredCols.length === 0 && !name.toLowerCase().includes(search.toLowerCase())) {
    return null;
  }

  return (
    <div className="mb-0.5">
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-2 w-full px-2 py-2 hover:bg-slate-800 rounded-lg text-left transition-colors group"
      >
        <span className="text-slate-300 flex-shrink-0">
          {isOpen ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
        </span>
        <Table2 className="w-3.5 h-3.5 text-blue-500 flex-shrink-0" />
        <span className="text-sm font-medium text-slate-200 flex-1 truncate font-mono group-hover:text-blue-400 transition-colors">
          {name}
        </span>
        <div className="flex items-center gap-1.5 flex-shrink-0">
          {info.row_count >= 0 && (
            <span className="text-[10px] text-slate-400 font-mono">
              {info.row_count.toLocaleString()}
            </span>
          )}
          <span className="text-[10px] text-slate-300">
            {info.columns.length}c
          </span>
        </div>
      </button>

      {isOpen && (
        <div className="mb-1">
          {filteredCols.map(col => (
            <ColumnRow key={col.name} col={col} searchTerm={search} />
          ))}
          {!search && info.foreign_keys?.length > 0 && (
            <div className="pl-8 pr-3 py-1 space-y-0.5">
              {info.foreign_keys.map((fk, i) => (
                <div key={i} className="flex items-center gap-1.5 py-0.5 text-[10px] text-slate-400">
                  <Link className="w-3 h-3 flex-shrink-0 text-slate-300" />
                  <span className="font-mono">{fk.from_cols.join(', ')}</span>
                  <span className="text-slate-300">→</span>
                  <span className="font-mono text-blue-400">{fk.to_table}.{fk.to_cols.join(', ')}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function SchemaExplorer() {
  const [search, setSearch] = useState('');
  const { activeConnectionId } = useQueryStore();
  const { data: schema, isLoading, error } = useSchema(activeConnectionId);

  if (!activeConnectionId) {
    return (
      <div className="flex flex-col items-center justify-center py-10 text-slate-400 text-xs gap-2">
        <Table2 className="w-7 h-7 opacity-30" />
        <p className="text-center px-4">Select a connection to explore the schema</p>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-10 text-slate-400 gap-2 text-sm">
        <Loader className="w-4 h-4 animate-spin" /> Loading schema…
      </div>
    );
  }

  if (error || !schema) {
    return (
      <div className="m-3 p-3 text-xs text-red-400 bg-red-900/20 rounded-lg border border-red-900/50">
        Failed to load schema. Test your connection first.
      </div>
    );
  }

  const tables = Object.entries(schema.tables || {});
  const filtered = search
    ? tables.filter(([name, info]) =>
        name.toLowerCase().includes(search.toLowerCase()) ||
        info.columns.some(c => c.name.toLowerCase().includes(search.toLowerCase()))
      )
    : tables;

  // Summary stats
  const totalCols = tables.reduce((sum, [, info]) => sum + info.columns.length, 0);
  const totalRows = tables.reduce((sum, [, info]) => sum + (info.row_count || 0), 0);

  return (
    <div className="flex flex-col h-full">
      {/* Search + stats */}
      <div className="px-3 pb-2 flex-shrink-0">
        <div className="relative mb-2">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-400" />
          <input
            type="text"
            placeholder="Search tables & columns…"
            value={search}
            onChange={e => setSearch(e.target.value)}
            className="input pl-8 text-xs py-1.5 bg-slate-900 border-slate-700 text-slate-300 placeholder-slate-500 focus:border-blue-500"
          />
        </div>
        <div className="flex items-center justify-between text-[10px] text-slate-400 px-0.5">
          <span>{tables.length} tables · {totalCols} columns</span>
          <span>{totalRows.toLocaleString()} total rows</span>
        </div>
        {schema.relationships?.length > 0 && (
          <div className="flex items-center gap-1 text-[10px] text-slate-400 px-0.5 mt-0.5">
            <Link className="w-3 h-3" />
            {schema.relationships.length} relationships
          </div>
        )}
      </div>

      {/* Tree */}
      <div className="flex-1 overflow-y-auto px-2 pb-4">
        {filtered.length === 0 ? (
          <div className="text-xs text-slate-400 text-center py-8 px-4">
            No tables match <span className="font-mono">"{search}"</span>
          </div>
        ) : (
          filtered.map(([name, info]) => (
            <TableNode
              key={name}
              name={name}
              info={info}
              search={search}
              defaultOpen={filtered.length === 1}
            />
          ))
        )}
      </div>
    </div>
  );
}
