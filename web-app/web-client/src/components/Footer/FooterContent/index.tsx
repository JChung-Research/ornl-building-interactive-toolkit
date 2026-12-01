// Modifications Copyright 2026 UT-Battelle, LLC
// SPDX-License-Identifier: Apache-2.0

import "./style.scss";

import { RouteProps } from "routes";
import moment from "moment";

export default function FooterContent(props: RouteProps) {
  return (
    <div className="footer-background">
      <div className="footer-content">
        <div className="footer-left"></div>
        <div className="footer-right">
          <div>Last update: {moment(process.env.REACT_APP_DATE).format("MMMM YYYY")}</div>
        </div>
      </div>
    </div>
  );
}
