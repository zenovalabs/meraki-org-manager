const initialDeployment = JSON.parse(
  document.getElementById("initial-deployment").textContent,
);
const defaultBlankDeployment = {
  organization: { id: "", name: "", management_details: [] },
  network: {
    id: "",
    name: "",
    product_types: ["camera"],
    time_zone: "Europe/Bratislava",
    tags: ["camera"],
    notes: "",
  },
  devices: [blankDevice(0), blankDevice(1)],
  options: {
    allow_reassign_devices: false,
    wait_for_device_seconds: 90,
    poll_interval_seconds: 3,
  },
  last_deployed_at: "",
};

const deviceList = document.getElementById("device-list");
const addDeviceButton = document.getElementById("add-device-button");
const loadConfigButton = document.getElementById("load-config-button");
const newConfigButton = document.getElementById("new-config-button");
const configSelector = document.getElementById("saved-config-selector");

function blankDevice(index = 0) {
  return {
    sku: "",
    serial: `Q234-ABCD-${String(index + 1).padStart(4, "0")}`,
    name: "",
    tags: [],
    notes: "",
  };
}

function createDeviceCard(device = blankDevice()) {
  const wrapper = document.createElement("div");
  wrapper.className = "device-card";
  wrapper.innerHTML = `
    <div class="device-card-header">
      <h4>Device</h4>
      <button type="button" class="delete-button">Remove</button>
    </div>
    <div class="grid">
      <div>
        <label>SKU</label>
        <input name="device_sku" required value="${escapeHtml(device.sku || "")}">
      </div>
      <div>
        <label>Serial number</label>
        <input name="device_serial" required value="${escapeHtml(device.serial || "")}">
      </div>
    </div>
    <label>Device name</label>
    <input name="device_name" required value="${escapeHtml(device.name || "")}">
    <label>Tags</label>
    <input name="device_tags" value="${escapeHtml((device.tags || []).join(", "))}">
    <label>Notes</label>
    <textarea name="device_notes" rows="2">${escapeHtml(device.notes || "")}</textarea>
  `;
  wrapper.querySelector(".delete-button").addEventListener("click", () => {
    if (deviceList.children.length > 1) {
      wrapper.remove();
    }
  });
  return wrapper;
}

function renderDevices(devices) {
  deviceList.innerHTML = "";
  const source = devices && devices.length ? devices : [blankDevice(0), blankDevice(1)];
  source.forEach((device, index) => {
    const enrichedDevice = { ...blankDevice(index), ...device };
    deviceList.appendChild(createDeviceCard(enrichedDevice));
  });
}

function applyDeployment(deployment) {
  document.getElementById("original-org-name").value = deployment.organization.name || "";
  document.getElementById("org-id").value = deployment.organization.id || "";
  document.getElementById("network-id").value = deployment.network.id || "";
  document.getElementById("last-deployed-at").value = deployment.last_deployed_at || "";
  document.getElementById("org-name").value = deployment.organization.name || "";
  document.getElementById("network-name").value = deployment.network.name || "";
  document.getElementById("network-time-zone").value =
    deployment.network.time_zone || "Europe/Bratislava";
  document.getElementById("network-tags").value = (deployment.network.tags || []).join(", ");
  document.getElementById("network-notes").value = deployment.network.notes || "";
  document.querySelector("input[name='allow_reassign_devices']").checked =
    Boolean(deployment.options.allow_reassign_devices);
  document.getElementById("wait-for-device-seconds").value =
    deployment.options.wait_for_device_seconds || 90;
  document.getElementById("poll-interval-seconds").value =
    deployment.options.poll_interval_seconds || 3;
  renderDevices(deployment.devices || []);
}

function resetForm() {
  const blank = structuredClone(defaultBlankDeployment);
  applyDeployment(blank);
  configSelector.value = "";
  document.getElementById("original-org-name").value = "";
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

addDeviceButton.addEventListener("click", () => {
  deviceList.appendChild(createDeviceCard(blankDevice(deviceList.children.length)));
});

loadConfigButton.addEventListener("click", async () => {
  const selected = configSelector.value;
  if (!selected) {
    resetForm();
    return;
  }
  const response = await fetch(`/api/configurations/${encodeURIComponent(selected)}`);
  if (!response.ok) {
    return;
  }
  const deployment = await response.json();
  applyDeployment(deployment);
});

newConfigButton.addEventListener("click", () => {
  resetForm();
});

applyDeployment(initialDeployment);
