import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Barcode, Boxes, DollarSign, PackagePlus, Tags, Trash2 } from "lucide-react";
import { DataTable } from "../components/DataTable";
import { KpiCard } from "../components/KpiCard";
import { ConfirmDialog, EmptyState, ErrorAlert, LoadingState } from "../components/StateFeedback";
import { apiClient } from "../services/api";

interface CategoryRecord {
  id: string;
  name: string;
  code: string;
}

interface ProductRecord extends Record<string, unknown> {
  id: string;
  sku: string;
  barcode: string;
  name: string;
  category: string | null;
  category_name?: string;
  unit_cost: string;
  selling_price: string;
  reorder_level: number;
  is_active: boolean;
}

export function ProductsPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [sku, setSku] = useState("");
  const [barcode, setBarcode] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [unitCost, setUnitCost] = useState("10.00");
  const [sellingPrice, setSellingPrice] = useState("18.00");
  const [reorderLevel, setReorderLevel] = useState(20);
  const [deleteTarget, setDeleteTarget] = useState<ProductRecord | null>(null);

  const productsQuery = useQuery({
    queryKey: ["products", categoryId],
    queryFn: async () => {
      const params = categoryId ? { category: categoryId } : undefined;
      const res = await apiClient.get<{ results: ProductRecord[] }>("/products/", { params });
      return res.data.results;
    },
    retry: false,
  });

  const categoriesQuery = useQuery({
    queryKey: ["product-categories"],
    queryFn: async () => {
      const res = await apiClient.get<{ results: CategoryRecord[] }>("/products/categories/");
      return res.data.results;
    },
    retry: false,
  });

  const generateCodes = useMutation({
    mutationFn: async () => {
      const res = await apiClient.post<{ sku: string; barcode: string }>("/products/generate-sku/", {
        name: name || "ITEM",
        category_code: "GEN",
      });
      return res.data;
    },
    onSuccess: (codes) => {
      setSku(codes.sku);
      setBarcode(codes.barcode);
    },
  });

  const createProduct = useMutation({
    mutationFn: async () => {
      await apiClient.post("/products/", {
        name,
        sku,
        barcode,
        category: categoryId || null,
        unit_cost: unitCost,
        selling_price: sellingPrice,
        reorder_level: reorderLevel,
      });
    },
    onSuccess: () => {
      setName("");
      setSku("");
      setBarcode("");
      queryClient.invalidateQueries({ queryKey: ["products"] });
    },
  });

  const deleteProduct = useMutation({
    mutationFn: async (id: string) => {
      await apiClient.delete(`/products/${id}/`);
    },
    onSuccess: () => {
      setDeleteTarget(null);
      queryClient.invalidateQueries({ queryKey: ["products"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createProduct.mutate();
  };

  const products = productsQuery.data ?? [];
  const categories = categoriesQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Product Catalog & SKUs</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Manage SKUs, EAN-13 barcodes, pricing, and reorder thresholds.
          </p>
        </div>
        <select
          aria-label="Filter by category"
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Categories</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.name}
            </option>
          ))}
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard label="Total Products" value={products.length} icon={Boxes} />
        <KpiCard label="Categories" value={categories.length} icon={Tags} tone="amber" />
        <KpiCard
          label="Active SKUs"
          value={products.filter((p) => p.is_active).length}
          icon={DollarSign}
          tone="emerald"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleSubmit}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <PackagePlus className="h-4 w-4 text-indigo-600" /> Add Product
          </h2>
          <input
            type="text"
            required
            placeholder="Product Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="flex gap-2">
            <input
              type="text"
              required
              placeholder="SKU"
              value={sku}
              onChange={(e) => setSku(e.target.value)}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <button
              type="button"
              onClick={() => generateCodes.mutate()}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-2 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <Barcode className="h-4 w-4 text-indigo-600" /> Auto
            </button>
          </div>
          <input
            type="text"
            placeholder="EAN-13 Barcode (optional)"
            value={barcode}
            onChange={(e) => setBarcode(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="grid grid-cols-3 gap-2">
            <input
              type="number"
              step="0.01"
              min="0"
              value={unitCost}
              onChange={(e) => setUnitCost(e.target.value)}
              placeholder="Cost"
              className="rounded-lg border border-slate-300 px-2.5 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              step="0.01"
              min="0"
              value={sellingPrice}
              onChange={(e) => setSellingPrice(e.target.value)}
              placeholder="Price"
              className="rounded-lg border border-slate-300 px-2.5 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              min="0"
              value={reorderLevel}
              onChange={(e) => setReorderLevel(Number(e.target.value))}
              placeholder="Reorder"
              className="rounded-lg border border-slate-300 px-2.5 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <button
            type="submit"
            disabled={createProduct.isPending}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {createProduct.isPending ? "Saving..." : "Create Product"}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          {productsQuery.isLoading ? (
            <LoadingState message="Loading product catalog..." />
          ) : productsQuery.isError ? (
            <ErrorAlert message="Unable to load products. Sign in with catalog permissions." />
          ) : products.length === 0 ? (
            <EmptyState
              title="Catalog is empty"
              description="Create a product or import a CSV/Excel catalog."
            />
          ) : (
            <DataTable
              data={products}
              columns={[
                { key: "sku", header: "SKU" },
                { key: "name", header: "Name" },
                { key: "barcode", header: "Barcode" },
                { key: "unit_cost", header: "Cost" },
                { key: "selling_price", header: "Price" },
                { key: "reorder_level", header: "Reorder" },
                {
                  key: "id",
                  header: "Actions",
                  render: (row) => (
                    <button
                      type="button"
                      aria-label={`Delete ${row.name}`}
                      onClick={() => setDeleteTarget(row)}
                      className="text-rose-600 hover:text-rose-700"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  ),
                },
              ]}
              searchPlaceholder="Search SKU, barcode, or product..."
            />
          )}
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Product"
        message={`Remove SKU ${deleteTarget?.sku ?? ""} (${deleteTarget?.name ?? ""})?`}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteProduct.mutate(deleteTarget.id)}
      />
    </div>
  );
}
