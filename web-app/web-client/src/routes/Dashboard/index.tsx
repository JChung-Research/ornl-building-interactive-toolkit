// Copyright 2026 UT-Battelle, LLC
// SPDX-License-Identifier: Apache-2.0

import Dashboard from "./Dashboard";
import RouteBase from "routes/RouteBase";

const Root = (props: any) => <RouteBase {...props} renderRoute={(p) => <Dashboard {...p} />} />;

export default Root;
